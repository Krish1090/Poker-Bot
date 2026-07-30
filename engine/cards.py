"""Card representation and the 52-card deck.

Cards are 2-char strings: rank in '23456789TJQKA', suit in 'shdc'.
e.g. 'As' = ace of spades, 'Td' = ten of diamonds, '9h' = nine of hearts.
Internally a card is an (rank:int 2..14, suit:str) tuple.
"""
from __future__ import annotations

RANKS = "23456789TJQKA"
SUITS = "shdc"
RANK_VAL = {r: i for i, r in enumerate(RANKS, start=2)}  # '2'->2 ... 'A'->14
VAL_RANK = {v: r for r, v in RANK_VAL.items()}

Card = tuple[int, str]  # (rank_value, suit_char)


def parse(card: str) -> Card:
    card = card.strip()
    if len(card) != 2:
        raise ValueError(f"bad card: {card!r}")
    r, s = card[0].upper(), card[1].lower()
    if r not in RANK_VAL or s not in SUITS:
        raise ValueError(f"bad card: {card!r}")
    return (RANK_VAL[r], s)


def parse_many(cards) -> list[Card]:
    """Accept a list/str of cards: ['As','Kd'] or 'As Kd' or 'AsKd'."""
    if isinstance(cards, str):
        cards = cards.split() if " " in cards else [cards[i:i + 2]
                                                    for i in range(0, len(cards), 2)]
    return [parse(c) if isinstance(c, str) else c for c in cards]


def to_str(card: Card) -> str:
    return f"{VAL_RANK[card[0]]}{card[1]}"


def full_deck() -> list[Card]:
    return [(RANK_VAL[r], s) for r in RANKS for s in SUITS]


def remaining_deck(dead) -> list[Card]:
    """All cards not in `dead` (an iterable of Card tuples)."""
    dead_set = set(dead)
    return [c for c in full_deck() if c not in dead_set]
