"""Live read-only loop: capture the table and print the detected game state.

Screen-reading test harness. Does NOT click -- it proves the bot can SEE the
table correctly. Run after calibrating; fix any mis-read region, then we wire
up decisions + ADB actions.

Usage:
    python watch.py                 # uses config/regions.json
    python watch.py --fps 2
    python watch.py --collect       # also harvest uncertain card crops (AFK)
"""
from __future__ import annotations

import argparse
import time

from pokerbot.adb import AdbDevice
from pokerbot.regions import TableLayout, DEFAULT_PATH
from pokerbot.state import StateReader
from pokerbot.collector import TemplateCollector


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_PATH))
    ap.add_argument("--serial", default=None, help="adb serial, e.g. 127.0.0.1:5555")
    ap.add_argument("--fps", type=float, default=1.0)
    ap.add_argument("--collect", action="store_true",
                    help="save low-confidence/new card crops to pending/ for later "
                         "labeling (label_templates.py). Great for AFK runs.")
    args = ap.parse_args()

    layout = TableLayout.load(args.config)
    sc = AdbDevice(serial=args.serial)
    if not sc.connect():
        raise SystemExit("Could not connect to BlueStacks via ADB.")
    reader = StateReader(layout)
    collector = TemplateCollector() if args.collect else None

    period = 1.0 / max(args.fps, 0.1)
    print("Watching table (Ctrl+C to stop)..." +
          (" [collecting templates]" if collector else "") + "\n")
    try:
        while True:
            frame = sc.grab()
            gs = reader.read(frame, collector=collector)
            print(gs.pretty())
            if collector:
                print(f"[collected {collector.saved} crops -> "
                      f"{collector.dir.name}/]")
            print("-" * 60)
            time.sleep(period)
    except KeyboardInterrupt:
        print("\nstopped.")
        if collector:
            print(f"harvested {collector.saved} crops this run. "
                  f"Run: python label_templates.py")


if __name__ == "__main__":
    main()
