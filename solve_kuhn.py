"""Solve Kuhn poker with CFR and print the equilibrium. Sanity/demo runner.

    python solve_kuhn.py            # 200k iterations
    python solve_kuhn.py 500000
"""
from __future__ import annotations

import sys

from cfr import CFRTrainer
from cfr.kuhn import KuhnPoker

CARD = {0: "J", 1: "Q", 2: "K"}


def label(key: str) -> str:
    return f"{CARD[int(key[0])]} after '{key[1:] or '(open)'}'"


def main():
    iters = int(sys.argv[1]) if len(sys.argv) > 1 else 200_000
    t = CFRTrainer(KuhnPoker())
    value = t.train(iters)
    print(f"iterations: {iters:,}")
    print(f"game value (player 0): {value:.5f}   (theoretical -1/18 = {-1/18:.5f})\n")
    print(f"{'infoset':<22}{'bet':>8}{'pass':>8}")
    for key, probs in t.strategy_table().items():
        print(f"{label(key):<22}{probs['b']:>8.3f}{probs['p']:>8.3f}")


if __name__ == "__main__":
    main()
