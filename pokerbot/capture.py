"""Screen capture for the poker client running in BlueStacks.

Ported from the proven dls_bot approach: find the BlueStacks window with
win32gui, then grab its on-screen client area with mss. This is fast (~10ms)
and reliable -- far quicker than ADB screencap (~250ms) -- and pairs with
ADB *taps* for input (see adb.py).

Coordinates everywhere are RATIOS (0-1) of the game frame, so calibration is
independent of window size / DPI / resolution.
"""
from __future__ import annotations

import logging

import numpy as np
import mss

try:
    import win32gui
    import win32con
except Exception:  # pragma: no cover - only importable on Windows
    win32gui = None
    win32con = None

logger = logging.getLogger(__name__)

# substring(s) used to locate the emulator window title
BLUESTACKS_TITLE = "BlueStacks"


class ScreenCapture:
    """Locate BlueStacks and grab fast screenshots of its game area."""

    def __init__(self, title: str = BLUESTACKS_TITLE):
        self.title = title
        self.hwnd = None
        self.game_rect = None  # {"left","top","width","height"} in screen px
        self.game_rect_from_overlay = False
        self._sct = mss.mss()

    # -- window discovery --------------------------------------------------
    def find_bluestacks(self) -> dict:
        """Find the emulator window; use the Keymap Overlay client rect as the
        game area when present (it frames the game content exactly)."""
        if win32gui is None:
            raise RuntimeError("pywin32 not available; needed for window capture.")

        _SKIP = ("overlay", "keymap", "toolbar", "notification", "tray")
        primary, overlay = [], []

        def _cb(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return
            t = win32gui.GetWindowText(hwnd) or ""
            if self.title.lower() not in t.lower():
                return
            tl = t.lower()
            if any(w in tl for w in ("overlay", "keymap")):
                overlay.append(hwnd)
            elif not any(w in tl for w in _SKIP):
                primary.append(hwnd)

        win32gui.EnumWindows(_cb, None)
        if not primary and not overlay:
            raise RuntimeError(
                f"No window matching '{self.title}' found. Is BlueStacks running "
                "with the poker app open?"
            )

        self.hwnd = (primary or overlay)[0]
        logger.info("emulator window: '%s' (hwnd=%s)",
                    win32gui.GetWindowText(self.hwnd), self.hwnd)

        src = overlay[0] if overlay else self.hwnd
        _, _, cw, ch = win32gui.GetClientRect(src)
        cx, cy = win32gui.ClientToScreen(src, (0, 0))
        self.game_rect = {"left": cx, "top": cy, "width": cw, "height": ch}
        self.game_rect_from_overlay = bool(overlay)
        logger.info("game_rect=%s (overlay=%s)", self.game_rect,
                    self.game_rect_from_overlay)
        return self.game_rect

    def ensure_found(self):
        if self.game_rect is None:
            self.find_bluestacks()

    # -- z-order helpers (keep the game unobstructed during a grab) --------
    def _set_topmost(self, on: bool):
        if win32gui is None or self.hwnd is None:
            return
        flag = win32con.HWND_TOPMOST if on else win32con.HWND_NOTOPMOST
        f = win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE
        try:
            win32gui.SetWindowPos(self.hwnd, flag, 0, 0, 0, 0, f)
        except Exception as e:  # pragma: no cover
            logger.debug("z-order: %s", e)

    # -- screenshot --------------------------------------------------------
    def grab(self, raise_window: bool = False) -> np.ndarray:
        """Capture the game area as a BGR numpy array.

        raise_window=True restores (if minimized) and brings the window to the
        front so nothing covers it (~0.2s slower). Leave False in tight loops
        when BlueStacks is already unobstructed.
        """
        self.ensure_found()
        if raise_window:
            self._bring_to_front()
        raw = self._sct.grab(self.game_rect)
        if raise_window:
            self._set_topmost(False)
        return np.array(raw)[:, :, :3]  # BGRA -> BGR

    def _bring_to_front(self):
        """Restore from minimized + raise BlueStacks above other windows."""
        if win32gui is None or self.hwnd is None:
            return
        import time
        try:
            if win32gui.IsIconic(self.hwnd):  # minimized
                win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
                time.sleep(0.2)
            self._set_topmost(True)
            try:
                win32gui.SetForegroundWindow(self.hwnd)
            except Exception:
                pass  # SetForegroundWindow can fail if we're not the active app
            time.sleep(0.2)  # let Windows repaint before grabbing
            # rect may have changed after restore; refresh it
            self.find_bluestacks()
        except Exception as e:  # pragma: no cover
            logger.debug("_bring_to_front: %s", e)

    # -- coordinate helpers ------------------------------------------------
    def ratio_to_screen(self, xr: float, yr: float) -> tuple[int, int]:
        self.ensure_found()
        gr = self.game_rect
        return (gr["left"] + int(xr * gr["width"]),
                gr["top"] + int(yr * gr["height"]))

    @property
    def game_width(self) -> int:
        self.ensure_found()
        return self.game_rect["width"]

    @property
    def game_height(self) -> int:
        self.ensure_found()
        return self.game_rect["height"]


def crop_ratio(frame: np.ndarray, region) -> np.ndarray:
    """Crop a ratio region {x1,y1,x2,y2} (0-1) from a BGR frame."""
    h, w = frame.shape[:2]
    x1 = int(region["x1"] * w); x2 = int(region["x2"] * w)
    y1 = int(region["y1"] * h); y2 = int(region["y2"] * h)
    return frame[y1:y2, x1:x2]
