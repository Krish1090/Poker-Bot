"""Heads-up push/fold No-Limit Hold'em — real NLHE, tractable to solve with CFR.

This is the smallest *real* NLHE subgame: short-stacked heads-up where the only
actions are jam (all-in) or fold. It exercises the full GTO pipeline on actual
hold'em cards — card abstraction (169 classes), bet abstraction (jam/fold),
real showdown evaluation — and it has KNOWN Nash equilibrium ranges to validate
against.

Setup (standard): player 0 = Small Blind (acts first), player 1 = Big Blind.
Blinds 0.5 / 1.0. Effective stack = `stack` big blinds. Tree:

    SB folds            -> SB -0.5
    SB jam, BB folds    -> SB +1.0   (wins BB's blind)
    SB jam, BB calls    -> showdown all-in for `stack`: winner +stack, tie 0

After a call, the 5-card board is dealt (chance) and the real evaluator decides
the showdown. With MCCFR the board is sampled, so showdown equity is learned in
expectation — no separate equity table needed.

State = (cards, history): cards is the ordered tuple dealt so far
(idx 0,1 = SB hole; 2,3 = BB hole; 4..8 = board); history in {'', 'j', 'f',
'jc', 'jf'} plus board-dealing.
"""
from __future__ import annotations

from cfr.core import Game
from engine.cards import full_deck
from engine.evaluator import evaluate
from .canon import canonical

JAM, FOLD, CALL = "j", "f", "c"


class PushFold(Game):
    def __init__(self, stack: float = 10.0, sb: float = 0.5, bb: float = 1.0):
        self.stack = stack
        self.sb = sb
        self.bb = bb
        self._deck = full_deck()

    # -- structure ---------------------------------------------------------
    def initial_state(self):
        return ((), "")

    def is_chance(self, state) -> bool:
        cards, history = state
        if len(cards) < 4:
            return True                       # dealing hole cards
        if history == "jc" and len(cards) < 9:
            return True                       # dealing the board after a call
        return False

    def chance_outcomes(self, state):
        cards, _ = state
        used = set(cards)
        remaining = [c for c in self._deck if c not in used]
        p = 1.0 / len(remaining)
        return [(c, p) for c in remaining]

    def is_terminal(self, state) -> bool:
        cards, history = state
        if history in ("f", "jf"):
            return True
        if history == "jc" and len(cards) == 9:
            return True
        return False

    def current_player(self, state) -> int:
        _, history = state
        return 0 if history == "" else 1      # SB opens, BB responds to a jam

    def legal_actions(self, state):
        _, history = state
        return [JAM, FOLD] if history == "" else [CALL, FOLD]

    def infoset_key(self, state) -> str:
        cards, _ = state
        if self.current_player(state) == 0:
            return f"SB {canonical(cards[0], cards[1])}"
        return f"BB {canonical(cards[2], cards[3])} v-jam"

    def apply(self, state, action):
        cards, history = state
        if self.is_chance(state):
            return (cards + (action,), history)
        return (cards, history + action)

    # -- payoffs (player 0 = SB) ------------------------------------------
    def utility_p0(self, state) -> float:
        cards, history = state
        if history == "f":
            return -self.sb                    # SB folds, loses small blind
        if history == "jf":
            return self.bb                     # BB folds to jam, SB wins BB blind
        # 'jc' showdown, both all-in for `stack`
        board = list(cards[4:9])
        sb_score = evaluate(list(cards[0:2]) + board)
        bb_score = evaluate(list(cards[2:4]) + board)
        if sb_score > bb_score:
            return self.stack
        if sb_score < bb_score:
            return -self.stack
        return 0.0
