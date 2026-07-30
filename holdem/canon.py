"""Card abstraction for hold'em hole cards.

The 1326 possible 2-card combos collapse to 169 strategically-distinct classes:
pairs (AA..22), suited hands (AKs..), and offsuit hands (AKo..). This is the
standard preflop card abstraction — CFR learns one strategy per class instead
of per exact combo.

A `Card` is engine.cards' (rank:int 2..14, suit:str) tuple.
"""
from __future__ import annotations

from engine.cards import VAL_RANK, Card


def canonical(c1: Card, c2: Card) -> str:
    """Canonical class key: 'AA', 'AKs', 'AKo', 'T9s', '72o', ..."""
    (r1, s1), (r2, s2) = c1, c2
    hi, lo = (r1, r2) if r1 >= r2 else (r2, r1)
    a, b = VAL_RANK[hi], VAL_RANK[lo]
    if hi == lo:
        return f"{a}{b}"            # pair, e.g. 'AA'
    suited = "s" if s1 == s2 else "o"
    return f"{a}{b}{suited}"        # e.g. 'AKs' / 'AKo'
