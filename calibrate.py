"""Interactive calibration: map the poker table to named ratio-regions.

Ported from the proven dls_bot region setter. Captures the BlueStacks window
with win32gui + mss, shows it in a resizable OpenCV window (WINDOW_NORMAL +
resizeWindow -- OpenCV maps mouse coords back to image space itself, which is
why drawing works reliably here), and you DRAG one box per element.

Per-element keys:
    drag mouse  -> draw a box
    ENTER       -> save the box (must have drawn one)
    s           -> skip this element
    r           -> retake the screenshot (grab a fresh frame)
    ESC         -> clear the current box

Different elements only appear in different game states (hole cards / buttons
aren't visible while "Waiting for players..."), so use 'r' to grab a fresh
frame once a hand is live. Regions save to config/regions.json as ratios.

The your-turn / betting view (big hole cards + sizing slider + Fold/Call/Raise)
only shows for a few seconds while your timer runs, which makes live boxing a
race. Pass --image to calibrate against a frozen screenshot instead: grab a good
your-turn frame once, then box every element at your leisure. 'r' reloads the
file (swap it to box a fuller table) rather than grabbing live.

Usage:
    python calibrate.py                          # live grab from BlueStacks
    python calibrate.py --serial 127.0.0.1:5555  # explicit device
    python calibrate.py --image frame.png        # box on a frozen screenshot
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from pokerbot.adb import AdbDevice
from pokerbot.regions import TableLayout, DEFAULT_PATH, region_from_box

NUM_SEATS = 5  # 5-max arena (seat 0 = hero, then clockwise)
MAX_W, MAX_H = 1440, 820  # cap the on-screen window size; image is NOT rescaled


class StillSource:
    """A frozen-frame stand-in for AdbDevice, so calibration can run off a saved
    PNG instead of a live grab. grab() re-reads the file each call, so 'r' picks
    up an externally-swapped screenshot (e.g. a fuller-table frame)."""

    def __init__(self, path: str):
        self.path = path
        img = cv2.imread(path)
        if img is None:
            raise SystemExit(f"Could not read --image {path!r}")
        self._img = img
        self.game_height, self.game_width = img.shape[:2]
        self.serial = f"image:{Path(path).name}"

    def connect(self) -> bool:
        return True

    def grab(self):
        img = cv2.imread(self.path)
        return img if img is not None else self._img

    def label(self) -> str:
        return Path(self.path).name


class MultiStillSource:
    """Several frozen frames you can flip between with n/p while calibrating.
    Lets each element be boxed on a frame that actually shows it - e.g. the
    dealer button at each seat needs frames from different hands, the river needs
    a 5-card board, the slider needs a your-turn frame."""

    def __init__(self, paths):
        loaded = [(p, cv2.imread(p)) for p in paths]
        loaded = [(p, f) for p, f in loaded if f is not None]
        if not loaded:
            raise SystemExit(f"No readable images among {len(list(paths))} path(s)")
        self.paths = [p for p, _ in loaded]
        self.frames = [f for _, f in loaded]
        self.idx = 0
        self.game_height, self.game_width = self.frames[0].shape[:2]
        self.serial = f"images:{len(self.frames)} frames"

    def connect(self) -> bool:
        return True

    def grab(self):
        return self.frames[self.idx]

    def next(self):
        self.idx = (self.idx + 1) % len(self.frames)
        return self.frames[self.idx]

    def prev(self):
        self.idx = (self.idx - 1) % len(self.frames)
        return self.frames[self.idx]

    def label(self) -> str:
        return f"{self.idx + 1}/{len(self.frames)} {Path(self.paths[self.idx]).name}"


class BoxDrawer:
    """Drag one rectangle. Mouse coords arrive already in image space."""

    def __init__(self):
        self.drawing = False
        self.start = None
        self.end = None
        self.box = None  # (x1, y1, x2, y2)

    def cb(self, event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            self.drawing = True
            self.start = (x, y)
            self.end = (x, y)
            self.box = None
        elif event == cv2.EVENT_MOUSEMOVE and self.drawing:
            self.end = (x, y)
        elif event == cv2.EVENT_LBUTTONUP and self.drawing:
            self.drawing = False
            self.end = (x, y)
            x1, y1 = min(self.start[0], self.end[0]), min(self.start[1], self.end[1])
            x2, y2 = max(self.start[0], self.end[0]), max(self.start[1], self.end[1])
            if x2 - x1 >= 5 and y2 - y1 >= 5:
                self.box = (x1, y1, x2, y2)

    def overlay(self, img):
        out = img.copy()
        if self.box is not None:
            x1, y1, x2, y2 = self.box
            tint = out.copy()
            cv2.rectangle(tint, (x1, y1), (x2, y2), (0, 200, 255), -1)
            cv2.addWeighted(tint, 0.20, out, 0.80, 0, out)
            cv2.rectangle(out, (x1, y1), (x2, y2), (0, 200, 255), 2)
        elif self.start and self.end and self.drawing:
            cv2.rectangle(out, self.start, self.end, (0, 200, 255), 2)
        return out


def _fit(shape):
    """On-screen window size that preserves the frame's aspect ratio inside the
    MAX_W x MAX_H bound. Portrait frames (900x1600) stay tall instead of being
    stretched wide. The image itself is never rescaled, so mouse->image mapping
    stays exact under WINDOW_NORMAL."""
    h, w = shape[:2]
    scale = min(MAX_W / w, MAX_H / h)
    return max(1, int(w * scale)), max(1, int(h * scale))


def pick(sc, frame, prompt: str):
    """Draw one box for `prompt`. Returns (ratio_region|None, frame, action).

    action is 'saved', 'skipped', or 'stop' (ESC at the start of a section).
    `frame` is returned because 'r' replaces it with a fresh capture.
    """
    win = "calibrate"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win, *_fit(frame.shape))
    drawer = BoxDrawer()
    cv2.setMouseCallback(win, drawer.cb)
    multi = hasattr(sc, "next")
    nav = "n/p=frame" if multi else "r=retake"
    print(f"  -> {prompt}   (drag box | ENTER=save  s=skip  {nav}  ESC=clear)")

    while True:
        disp = drawer.overlay(frame)
        cv2.rectangle(disp, (0, 0), (disp.shape[1], 24), (20, 20, 20), -1)
        hud = f"{prompt}  |  ENTER=save  s=skip  {nav}  ESC=clear"
        if hasattr(sc, "label"):
            hud += f"   [{sc.label()}]"
        cv2.putText(disp, hud, (10, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (0, 200, 255), 1)
        cv2.imshow(win, disp)
        key = cv2.waitKey(20) & 0xFF

        if key in (13, 10):                       # ENTER
            if drawer.box is None:
                print("     ! draw a box first (or press s to skip)")
                continue
            return region_from_box(drawer.box, frame.shape), frame, "saved"
        if key in (ord("s"), ord("S")):
            return None, frame, "skipped"
        if multi and key in (ord("n"), ord("N")):   # next frame (box is kept)
            frame = sc.next()
            print(f"     frame {sc.label()}")
        elif multi and key in (ord("p"), ord("P")):  # previous frame
            frame = sc.prev()
            print(f"     frame {sc.label()}")
        elif key in (ord("r"), ord("R")):
            frame = sc.grab()
            drawer = BoxDrawer()
            cv2.setMouseCallback(win, drawer.cb)
            print(f"     retaken: {frame.shape[1]}x{frame.shape[0]}")
        elif key == 27:                           # ESC clears box
            drawer = BoxDrawer()
            cv2.setMouseCallback(win, drawer.cb)


def pick_many(sc, frame, prompt, n):
    out = []
    for i in range(n):
        region, frame, action = pick(sc, frame, f"{prompt} #{i + 1}")
        if action == "saved":
            out.append(region)
        else:
            break
    return out, frame


SECTION_ORDER = [
    "hero_cards", "board_cards", "pot", "seat_stacks", "seat_bets",
    "dealer_markers", "seat_active", "btn_fold", "btn_call", "btn_raise",
    "bet_slider", "turn_indicator",
]


def _is_empty(value) -> bool:
    return value is None or value == []


def _missing_sections(layout) -> list[str]:
    return [name for name in SECTION_ORDER if _is_empty(getattr(layout, name))]


def _set_index(lst, idx, region):
    while len(lst) <= idx:
        lst.append(None)
    lst[idx] = region


def calibrate_section(name, sc, frame, layout):
    """Calibrate one named section (or a single board card 'boardN', 1-indexed)
    into `layout`. Returns the (possibly retaken) frame."""
    if name == "hero_cards":
        print("\n== HERO (your hole cards) ==")
        layout.hero_cards, frame = pick_many(sc, frame, "hero hole card", 2)
    elif name == "board_cards":
        print("\n== BOARD (community cards, left->right) ==")
        layout.board_cards, frame = pick_many(sc, frame, "board card", 5)
    elif name.startswith("board") and name[5:].isdigit():
        i = int(name[5:]) - 1
        print(f"\n== BOARD card #{i + 1} ==")
        region, frame, action = pick(sc, frame, f"board card #{i + 1}")
        if action == "saved":
            _set_index(layout.board_cards, i, region)
    elif name == "pot":
        print("\n== POT ==")
        layout.pot, frame, _ = pick(sc, frame, "pot amount text")
    elif name == "seat_stacks":
        print("\n== SEAT STACKS (seat 0 = hero, clockwise) ==")
        layout.seat_stacks, frame = pick_many(sc, frame, "seat stack text", NUM_SEATS)
    elif name == "seat_bets":
        print("\n== SEAT BETS (current bet in front of each seat) ==")
        layout.seat_bets, frame = pick_many(sc, frame, "seat bet text", NUM_SEATS)
    elif name == "dealer_markers":
        print("\n== DEALER BUTTON spots (where the 'D' chip sits at each seat) ==")
        layout.dealer_markers, frame = pick_many(sc, frame, "dealer-button spot", NUM_SEATS)
    elif name == "seat_active":
        print("\n== SEAT ACTIVE (opponent card-backs; detects who's folded) ==")
        print(f"   Seat 0 = hero is skipped (you see your own cards). Box the "
              f"{NUM_SEATS - 1} OPPONENTS in the SAME clockwise order as seat "
              f"stacks, so opponent #N lines up with seat N.")
        opp, frame = pick_many(sc, frame, "opponent card-backs", NUM_SEATS - 1)
        # index 0 = hero (None, always active); 1..N-1 = the opponents
        layout.seat_active = ([None] + opp) if opp else []
    elif name == "btn_fold":
        layout.btn_fold, frame, _ = pick(sc, frame, "FOLD button")
    elif name == "btn_call":
        layout.btn_call, frame, _ = pick(sc, frame, "CALL/CHECK button")
    elif name == "btn_raise":
        layout.btn_raise, frame, _ = pick(sc, frame, "RAISE/BET button")
    elif name == "bet_slider":
        print("\n== BET SLIDER (the sizing panel: presets + / - + track) ==")
        print("   This is the primary 'is it our turn?' signal - box the whole panel.")
        layout.bet_slider, frame, _ = pick(sc, frame, "bet/raise sizing slider panel")
    elif name == "turn_indicator":
        print("\n== TURN INDICATOR (optional fallback; slider is preferred) ==")
        layout.turn_indicator, frame, _ = pick(sc, frame, "turn indicator (optional)")
    else:
        print(f"  ! unknown section: {name}  (skipped)")
    return frame


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default=None, help="adb serial, e.g. 127.0.0.1:5555")
    ap.add_argument("--image", default=None,
                    help="calibrate against a frozen screenshot instead of a live grab")
    ap.add_argument("--frames", default=None,
                    help="directory of frozen frames; flip between them with n/p "
                         "(box the dealer button at each seat, the river, etc. on "
                         "whichever frame shows it)")
    ap.add_argument("--only", default=None,
                    help="comma list of sections to (re)calibrate, keeping the rest. "
                         "Names: " + ", ".join(SECTION_ORDER) + "; plus board1..board5 "
                         "for a single board card and 'missing' for every empty section. "
                         "e.g. --only missing,board4,board5")
    ap.add_argument("--out", default=str(DEFAULT_PATH))
    args = ap.parse_args()

    if args.frames:
        paths = sorted(str(p) for p in Path(args.frames).glob("*.png"))
        if not paths:
            raise SystemExit(f"No .png frames in {args.frames}")
        sc = MultiStillSource(paths)
        print(f"Calibrating on {len(paths)} frozen frames from {args.frames}  "
              f"(n/p to switch frame)")
    elif args.image:
        sc = StillSource(args.image)
        print(f"Calibrating on frozen frame: {sc.game_width}x{sc.game_height}  ({sc.serial})")
    else:
        sc = AdbDevice(serial=args.serial)
        if not sc.connect():
            raise SystemExit("Could not connect to BlueStacks via ADB. Enable ADB in "
                             "BlueStacks Settings -> Advanced, then retry.")
        print(f"ADB framebuffer: {sc.game_width}x{sc.game_height}  ({sc.serial})")
    frame = sc.grab()

    # Preserve previously-saved regions; only the chosen sections get redrawn.
    out_path = Path(args.out)
    if out_path.exists():
        layout = TableLayout.load(out_path)
        print(f"Loaded existing layout from {out_path}")
    else:
        layout = TableLayout()

    if args.only:
        sections = []
        for tok in (t.strip() for t in args.only.split(",")):
            if not tok:
                continue
            if tok == "missing":
                miss = _missing_sections(layout)
                print(f"  'missing' -> {', '.join(miss) or '(none)'}")
                sections.extend(miss)
            else:
                sections.append(tok)
    else:
        sections = list(SECTION_ORDER)

    print(f"\nCalibrating: {', '.join(sections) or '(nothing)'}")
    print("Keys: drag=box  ENTER=save  s=skip  r=reload frame  ESC=clear")
    for name in sections:
        frame = calibrate_section(name, sc, frame, layout)

    cv2.destroyAllWindows()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    layout.save(out_path)
    print(f"\nSaved layout -> {out_path}")


if __name__ == "__main__":
    main()
