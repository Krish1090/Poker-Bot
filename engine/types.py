"""Input/output types for the decision engine.

`Spot` is the normalized situation the engine reasons about -- deliberately
decoupled from the screen-reader's GameState. At integration time we map the
scraped GameState onto a Spot; the engine never touches pixels.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# action kinds
FOLD, CHECK, CALL, RAISE, ALL_IN = "fold", "check", "call", "raise", "all_in"


@dataclass
class Spot:
    hero: list[str]                 # ['As', 'Kd']
    board: list[str] = field(default_factory=list)   # [] preflop, 3/4/5 later
    pot: float = 0.0                # chips in the pot before hero acts
    to_call: float = 0.0            # chips hero must put in to continue (0 => can check)
    num_opponents: int = 1          # opponents still live in the hand
    hero_stack: float = 0.0         # hero's remaining chips
    big_blind: float = 1.0          # for sizing in BB terms
    min_raise: float = 0.0          # min legal TOTAL bet/raise (0 => derive from BB)
    in_position: bool = True        # acting after opponents this street?

    @property
    def street(self) -> str:
        return {0: "preflop", 3: "flop", 4: "turn", 5: "river"}.get(len(self.board), "?")

    @property
    def can_check(self) -> bool:
        return self.to_call <= 0


@dataclass
class Decision:
    action: str                     # FOLD / CHECK / CALL / RAISE / ALL_IN
    amount: float = 0.0             # TOTAL chips hero commits this action
    equity: float = 0.0             # estimated win probability [0,1]
    pot_odds: float = 0.0           # break-even equity needed to call
    confidence: float = 1.0         # how sure the engine is (0..1)
    rationale: str = ""             # human-readable explanation (the "suggestion")

    def __str__(self) -> str:
        amt = f" {self.amount:g}" if self.action in (RAISE, CALL, ALL_IN) else ""
        return (f"{self.action.upper()}{amt}  "
                f"(eq {self.equity:.0%}, need {self.pot_odds:.0%}) - {self.rationale}")
