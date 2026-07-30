"""Poker hand evaluation.

rank5() scores a 5-card hand as a comparable tuple (bigger = better).
evaluate() scores the best 5-of-7 (or any 5..7 cards) the same way.

The tuple's first element is the hand category (0 high card .. 8 straight
flush); the rest are tiebreakers in descending importance, so plain tuple
comparison gives the correct poker ordering, including kickers.
"""
from __future__ import annotations

from collections import Counter
from itertools import combinations

from .cards import Card

# category constants (higher is better)
HIGH_CARD, PAIR, TWO_PAIR, TRIPS, STRAIGHT, FLUSH, FULL_HOUSE, QUADS, STRAIGHT_FLUSH = range(9)

CATEGORY_NAMES = {
    HIGH_CARD: "high card", PAIR: "pair", TWO_PAIR: "two pair", TRIPS: "three of a kind",
    STRAIGHT: "straight", FLUSH: "flush", FULL_HOUSE: "full house", QUADS: "four of a kind",
    STRAIGHT_FLUSH: "straight flush",
}


def _straight_high(rank_set: set[int]) -> int | None:
    """Highest card of a 5-long straight within rank_set, or None.
    Handles the wheel (A-2-3-4-5, high card = 5)."""
    for high in range(14, 4, -1):
        if all((high - i) in rank_set for i in range(5)):
            return high
    if {14, 2, 3, 4, 5} <= rank_set:  # wheel
        return 5
    return None


def rank5(cards: list[Card]) -> tuple:
    """Score exactly 5 cards."""
    ranks = sorted((c[0] for c in cards), reverse=True)
    suits = [c[1] for c in cards]
    is_flush = len(set(suits)) == 1
    sh = _straight_high(set(ranks))

    if is_flush and sh is not None:
        return (STRAIGHT_FLUSH, sh)

    counts = Counter(ranks)
    # order ranks by (count desc, rank desc) -> correct tiebreak ordering
    ordered = sorted(counts.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    pattern = [cnt for _, cnt in ordered]
    by_count = [r for r, _ in ordered]

    if pattern[0] == 4:
        return (QUADS, by_count[0], by_count[1])
    if pattern[0] == 3 and pattern[1] >= 2:
        return (FULL_HOUSE, by_count[0], by_count[1])
    if is_flush:
        return (FLUSH, *ranks)
    if sh is not None:
        return (STRAIGHT, sh)
    if pattern[0] == 3:
        return (TRIPS, by_count[0], *by_count[1:3])
    if pattern[0] == 2 and pattern[1] == 2:
        hi, lo = sorted(by_count[:2], reverse=True)
        return (TWO_PAIR, hi, lo, by_count[2])
    if pattern[0] == 2:
        return (PAIR, by_count[0], *by_count[1:4])
    return (HIGH_CARD, *ranks)


def evaluate(cards: list[Card]) -> tuple:
    """Best 5-card score from 5, 6, or 7 cards."""
    if len(cards) == 5:
        return rank5(cards)
    if len(cards) < 5:
        raise ValueError("need at least 5 cards to evaluate")
    return max(rank5(list(c)) for c in combinations(cards, 5))


def category_name(score: tuple) -> str:
    return CATEGORY_NAMES.get(score[0], "?")
