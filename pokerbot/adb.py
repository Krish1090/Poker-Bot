"""ADB device: capture (screencap) AND input (tap) for BlueStacks.

Why ADB screencap for capture: it grabs the pure Android framebuffer -- no
BlueStacks chrome, no overlapping desktop windows (Google Meet etc.), at the
exact Android resolution. The captured frame IS the tap coordinate space, so a
calibrated ratio maps 1:1 to a tap. ~250ms/grab, which is nothing for poker.

Note: we derive width/height from the screencap frame, not `wm size` -- the
poker app forces portrait, so the framebuffer (900x1600) is rotated vs the
reported physical size (1600x900). `input tap` uses the framebuffer space, so
the frame dims are the correct ones.

Setup:
  1. BlueStacks -> Settings -> Advanced -> enable Android Debug Bridge (ADB).
  2. adb on PATH / ADB_PATH, or the bundled HD-Adb.exe is auto-found.
  3. dev = AdbDevice(); dev.connect()
"""
from __future__ import annotations

import os
import shutil
import subprocess
import logging

import numpy as np
import cv2

logger = logging.getLogger(__name__)

DEFAULT_PORTS = ["127.0.0.1:5555", "127.0.0.1:5565", "127.0.0.1:5575",
                 "127.0.0.1:5585"]

# Prefer a full platform-tools adb (supports exec-out screencap reliably) over
# the BlueStacks-bundled HD-Adb.exe, which can fail on screencap when an adb
# server of a different version is already running.
_ADB_CANDIDATES = [
    r"C:\platform-tools\adb.exe",
    r"C:\Users\krish\OneDrive\Desktop\Demo\dls_bot\adb.exe",
    r"C:\Program Files\BlueStacks_nxt\HD-Adb.exe",
]


def _find_adb() -> str:
    env = os.environ.get("ADB_PATH")
    if env and os.path.exists(env):
        return env
    on_path = shutil.which("adb")
    if on_path:
        return on_path
    for c in _ADB_CANDIDATES:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(
        "adb not found. Install Android platform-tools or set ADB_PATH.")


class AdbDevice:
    """Capture + tap a BlueStacks instance over ADB."""

    def __init__(self, serial: str | None = None, ports=None):
        self.adb = _find_adb()
        self.serial = serial
        self.ports = ports or DEFAULT_PORTS
        self.w = None  # framebuffer width  (== tap x space)
        self.h = None  # framebuffer height (== tap y space)

    # -- connection --------------------------------------------------------
    def _adb_connect(self, port: str) -> bool:
        r = subprocess.run([self.adb, "connect", port],
                           capture_output=True, text=True, timeout=10)
        return "connected" in (r.stdout + r.stderr).lower()

    def connect(self) -> bool:
        # Always (re)establish the connection -- the adb server may have been
        # restarted by another adb binary, dropping prior connections.
        if self.serial is not None:
            self._adb_connect(self.serial)
        else:
            for port in self.ports:
                if self._adb_connect(port):
                    self.serial = port
                    break
        if self.serial is None:
            logger.warning("ADB: could not connect on ports %s", self.ports)
            return False
        # derive true framebuffer dims from an actual grab (handles rotation)
        frame = self.grab()
        self.h, self.w = frame.shape[:2]
        logger.info("ADB connected: %s  framebuffer %sx%s",
                    self.serial, self.w, self.h)
        return True

    def _args(self, *a):
        return [self.adb, "-s", self.serial, *a]

    # -- capture -----------------------------------------------------------
    def grab(self) -> np.ndarray:
        """Screenshot the Android framebuffer as a BGR numpy array."""
        if self.serial is None:
            raise RuntimeError("AdbDevice not connected (call connect()).")
        out = subprocess.run(self._args("exec-out", "screencap", "-p"),
                             capture_output=True, check=True, timeout=15)
        arr = np.frombuffer(out.stdout, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise RuntimeError("screencap returned no decodable image")
        return img

    # interface parity with the old ScreenCapture (used by calibrate/watch)
    def find_bluestacks(self):
        if self.w is None:
            self.connect()
        return {"width": self.w, "height": self.h}

    @property
    def game_width(self) -> int:
        return self.w

    @property
    def game_height(self) -> int:
        return self.h

    # -- input -------------------------------------------------------------
    def tap_ratio(self, xr: float, yr: float) -> None:
        if self.w is None:
            raise RuntimeError("AdbDevice not connected.")
        ax = max(0, min(self.w - 1, int(xr * self.w)))
        ay = max(0, min(self.h - 1, int(yr * self.h)))
        subprocess.run(self._args("shell", "input", "tap", str(ax), str(ay)),
                       capture_output=True, timeout=5)

    def tap_region(self, region) -> None:
        self.tap_ratio((region["x1"] + region["x2"]) / 2,
                       (region["y1"] + region["y2"]) / 2)
