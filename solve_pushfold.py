"""Solve heads-up push/fold NLHE and save the blueprint for the bot.

    python solve_pushfold.py                 # 12bb, 600k iters, saves blueprint
    python solve_pushfold.py 15 1000000      # 15bb, 1M iters

Prints the SB jam range and BB call range as a 13x13 grid (rows/cols A..2;
upper triangle = suited, lower = offsuit, diagonal = pairs).
"""
from __future__ import annotations

import sys

from holdem.blueprint import train_pushfold, DEFAULT_PATH
from holdem.pushfold import JAM, CALL

RANKS = "AKQJT98765432"


def grid(bp, role, action):
    print(f"\n{role} {'jam' if action==JAM else 'call'} range "
          f"(suited=upper-right, offsuit=lower-left, pairs=diagonal):")
    header = "    " + " ".join(f"{r:>3}" for r in RANKS)
    print(header)
    for i, r1 in enumerate(RANKS):
        row = [f"{r1:>2} "]
        for j, r2 in enumerate(RANKS):
            hi, lo = (r1, r2) if i <= j else (r2, r1)
            suited = "s" if i < j else ("o" if i > j else "")
            # build a representative hand string
            if i == j:
                hand = f"{r1}h{r1}s"
            elif suited == "s":
                hand = f"{hi}h{lo}h"
            else:
                hand = f"{hi}h{lo}s"
            p = bp.action_probs(role, hand).get(action, 0.0)
            cell = " . " if p < 0.005 else (f"{int(round(p*100)):>3}")
            row.append(cell)
        print(" ".join(row))


def main():
    stack = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
    iters = int(sys.argv[2]) if len(sys.argv) > 2 else 600_000
    print(f"solving push/fold: stack={stack}bb iters={iters:,} ...")
    bp = train_pushfold(stack=stack, iterations=iters, seed=0)
    bp.save()
    print(f"saved blueprint -> {DEFAULT_PATH}")
    print(f"SB jam frequency  = {bp.jam_frequency():.3f}")
    print(f"BB call frequency = {bp.call_frequency():.3f}")
    grid(bp, "SB", JAM)
    grid(bp, "BB", CALL)


if __name__ == "__main__":
    main()
