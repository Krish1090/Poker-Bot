"""Grab one ADB frame and save it to a PNG.

Single frame (for boxing a your-turn / betting view):
    python grab.py                                  # -> config/calib/calib_frame.png
    python calibrate.py --image config/calib/calib_frame.png

Multiple frames (when one screenshot can't show everything - e.g. the dealer
button sits at a different seat each hand). Run --multi several times at
different moments; each call adds an auto-numbered frame:
    python grab.py --multi          # -> config/calib/frames/00.png, then 01.png, ...
    python grab.py --multi          # (run again next hand, button moved)
    python calibrate.py --frames config/calib/frames --only missing,board4,board5
Then flip between frames with n/p while boxing.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from pokerbot.adb import AdbDevice

FRAMES_DIR = "config/calib/frames"


def _next_path(directory: str) -> Path:
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    nums = [int(p.stem) for p in d.glob("*.png") if p.stem.isdigit()]
    return d / f"{(max(nums) + 1) if nums else 0:02d}.png"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default=None, help="adb serial, e.g. 127.0.0.1:5555")
    ap.add_argument("--out", default="config/calib/calib_frame.png")
    ap.add_argument("--dir", default=None,
                    help="save an auto-numbered frame into this directory")
    ap.add_argument("--multi", action="store_true",
                    help=f"shorthand for --dir {FRAMES_DIR}")
    args = ap.parse_args()

    dev = AdbDevice(serial=args.serial)
    if not dev.connect():
        raise SystemExit("Could not connect to BlueStacks via ADB. Enable ADB in "
                         "BlueStacks Settings -> Advanced, then retry.")
    frame = dev.grab()

    directory = args.dir or (FRAMES_DIR if args.multi else None)
    if directory:
        out = _next_path(directory)
    else:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), frame)
    print(f"saved {frame.shape[1]}x{frame.shape[0]} -> {out}")


if __name__ == "__main__":
    main()
