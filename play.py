"""The bot's main loop: see the table, decide, and (optionally) act.

    python play.py                      # SUGGEST-ONLY (dry-run): prints decisions
    python play.py --act                # actually tap fold/call/raise via ADB
    python play.py --bb 50 --fps 2

Safety:
  * Dry-run by DEFAULT. Taps happen only with --act.
  * Acts only when it's our turn AND the read confidence is high enough.
  * Debounced: acts once per turn, then waits for the turn to pass before acting
    again (so it can't spam the same decision).

Strategy comes from pokerbot.brain.Brain: short-stack heads-up preflop -> the
GTO push/fold blueprint; everything else -> the equity heuristic engine.
"""
from __future__ import annotations

import argparse
import time

from pokerbot.adb import AdbDevice
from pokerbot.regions import TableLayout, DEFAULT_PATH
from pokerbot.state import StateReader
from pokerbot.brain import Brain
from pokerbot.actions import Actor
from pokerbot.opponents import TableModel
from pokerbot.handtracker import HandTracker


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(DEFAULT_PATH))
    ap.add_argument("--serial", default=None, help="adb serial, e.g. 127.0.0.1:5555")
    ap.add_argument("--bb", type=float, default=1.0, help="big blind size (chips)")
    ap.add_argument("--fps", type=float, default=1.5)
    ap.add_argument("--hero-seat", type=int, default=0)
    ap.add_argument("--min-conf", type=float, default=0.3)
    ap.add_argument("--act", action="store_true",
                    help="actually tap (default: suggest only / dry-run)")
    ap.add_argument("--no-exploit", action="store_true",
                    help="disable opponent-modeling adjustments")
    ap.add_argument("--reset-opponents", action="store_true",
                    help="start opponent stats fresh (ignore saved profiles)")
    ap.add_argument("--collect", action="store_true",
                    help="harvest low-confidence/new card crops while playing "
                         "(label later with label_templates.py)")
    args = ap.parse_args()

    layout = TableLayout.load(args.config)
    dev = AdbDevice(serial=args.serial)
    if not dev.connect():
        raise SystemExit("Could not connect to BlueStacks via ADB.")
    reader = StateReader(layout)
    from pokerbot.collector import TemplateCollector
    collector = TemplateCollector() if args.collect else None

    # opponent modeling: persisted across sessions so reads carry over.
    table = TableModel() if args.reset_opponents else TableModel.load()
    tracker = HandTracker(table, hero_seat=args.hero_seat, big_blind=args.bb)
    from pokerbot.exploit import ExploitConfig
    brain = Brain(big_blind=args.bb, min_confidence=args.min_conf, table=table,
                  exploit_cfg=ExploitConfig(enabled=not args.no_exploit))
    actor = Actor(dev, layout, dry_run=not args.act)

    mode = "ACTING" if args.act else "SUGGEST-ONLY (dry-run)"
    has_bp = brain.multistack is not None or brain.blueprint is not None
    print(f"playing — {mode}. blueprint:{has_bp} exploit:{not args.no_exploit} "
          f"known-opponents:{len(table.players)}. Ctrl+C to stop.\n")

    period = 1.0 / max(args.fps, 0.1)
    acted_this_turn = False
    try:
        while True:
            frame = dev.grab()
            gs = reader.read(frame, collector=collector)
            tracker.update(gs)            # learn from what opponents just did
            print(gs.pretty())

            if gs.our_turn and not acted_this_turn:
                decision = brain.decide(gs, hero_seat=args.hero_seat)
                print(f"  DECISION: {decision}")
                result = actor.execute(decision)
                print(f"  ACTION:   {result}")
                acted_this_turn = True
            elif not gs.our_turn:
                acted_this_turn = False  # reset once the turn passes

            print("-" * 70)
            time.sleep(period)
    except KeyboardInterrupt:
        print("\nstopped.")
    finally:
        table.save()                      # persist what we learned this session
        print(f"saved opponent profiles ({len(table.players)} players).")
        if collector and collector.saved:
            print(f"harvested {collector.saved} card crops. "
                  f"Run: python label_templates.py")


if __name__ == "__main__":
    main()
