"""Poker decision engine (importable; integrate with the bot later).

Quick use:
    from engine import PokerEngine, Spot
    eng = PokerEngine()
    d = eng.decide(Spot(hero=['As','Ks'], board=['Ah','7d','2c'],
                        pot=100, to_call=40, num_opponents=2,
                        hero_stack=900, big_blind=10, in_position=True))
    print(d)            # -> RAISE 140  (eq 78%, need 29%) - flop: ... raise for value

The engine reasons over a normalized `Spot` and returns a `Decision` (action +
sizing + equity + rationale). It never touches the screen - the bot maps its
scraped GameState onto a Spot at integration time.
"""
from __future__ import annotations

from .types import Spot, Decision, FOLD, CHECK, CALL, RAISE, ALL_IN
from .equity import equity, required_equity
from .evaluator import evaluate, rank5, category_name
from .policy import decide
from . import cards


class PokerEngine:
    """Thin facade so callers don't import submodules directly."""

    def __init__(self, iters: int | None = None, seed: int | None = None):
        self.iters = iters
        self.seed = seed

    def decide(self, spot: Spot) -> Decision:
        return decide(spot, iters=self.iters, seed=self.seed)

    def suggest(self, spot: Spot) -> str:
        """Human-readable suggestion line (for an assist/overlay mode)."""
        return str(self.decide(spot))

    def equity(self, hero, board=(), num_opponents=1, iters=2000) -> float:
        return equity(hero, board, num_opponents, iters=iters, seed=self.seed)


__all__ = [
    "PokerEngine", "Spot", "Decision",
    "FOLD", "CHECK", "CALL", "RAISE", "ALL_IN",
    "equity", "required_equity", "evaluate", "rank5", "category_name", "cards",
]
