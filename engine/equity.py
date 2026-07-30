"""Monte Carlo equity: hero's chance of winning the showdown.

Given hero's hole cards, the current board, and the number of opponents, we
deal random opponent hands + remaining board cards many times and count how
often hero wins (splits counted as a fractional share). Opponents are assumed
to hold uniformly random hands -- a reasonable, slightly conservative baseline.
A later version can plug in per-opponent ranges instead of random hands.
"""
from __future__ import annotations

import random

from .cards import Card, parse_many, remaining_deck
from .evaluator import evaluate


def equity(hero, board=(), num_opponents: int = 1, iters: int = 2000,
           dead=(), seed: int | None = None) -> float:
    """Return hero equity in [0,1] vs `num_opponents` random hands.

    hero/board/dead accept lists of Card tuples or card strings.
    """
    rng = random.Random(seed)
    hero = parse_many(hero)
    board = parse_many(board)
    dead = parse_many(dead)
    if len(hero) != 2:
        raise ValueError("hero must have exactly 2 hole cards")
    if num_opponents < 1:
        return 1.0

    deck = remaining_deck(set(hero) | set(board) | set(dead))
    need_board = 5 - len(board)
    need = num_opponents * 2 + need_board

    total = 0.0
    for _ in range(iters):
        drawn = rng.sample(deck, need)
        runout = board + drawn[:need_board]
        idx = need_board
        hero_score = evaluate(hero + runout)
        best_opp = None
        for _o in range(num_opponents):
            opp = drawn[idx:idx + 2]; idx += 2
            s = evaluate(opp + runout)
            if best_opp is None or s > best_opp:
                best_opp = s
        if hero_score > best_opp:
            total += 1.0
        elif hero_score == best_opp:
            # split among everyone tied with hero (count opponents tied)
            tied = 1 + sum(
                1 for o in range(num_opponents)
                if evaluate(drawn[need_board + 2 * o:need_board + 2 * o + 2] + runout) == hero_score
            )
            total += 1.0 / tied
    return total / iters


def required_equity(pot: float, to_call: float) -> float:
    """Pot-odds break-even equity: the share you need to profitably call."""
    if to_call <= 0:
        return 0.0
    return to_call / (pot + to_call)
