"""Kuhn poker — the canonical CFR validation game.

Rules: 3-card deck (J<Q<K = 0<1<2), each player antes 1 and gets 1 card.
Player 0 acts first. Action 'p' = pass/check (or fold facing a bet), 'b' =
bet/call (1 chip). Terminal histories and player-0 payoffs:

    pp   -> showdown, pot 2,  winner +1
    bp   -> P1 folds,         P0 +1
    bb   -> showdown, pot 4,  winner +2
    pbp  -> P0 folds,         P0 -1
    pbb  -> showdown, pot 4,  winner +2

Kuhn is fully solved: the game value to player 0 is -1/18, and player 0 plays a
one-parameter family of equilibria (bluff Jack with freq a in [0,1/3], bet King
with freq 3a). We use those facts to prove the CFR engine is correct.

State = (cards, history): cards is a tuple of dealt cards (chance deals them
one at a time); history is the betting string.
"""
from __future__ import annotations

from .core import Game

PASS, BET = "p", "b"
_TERMINAL = {"pp", "bp", "bb", "pbp", "pbb"}


class KuhnPoker(Game):
    def initial_state(self):
        return ((), "")

    def is_chance(self, state) -> bool:
        cards, _ = state
        return len(cards) < 2

    def chance_outcomes(self, state):
        cards, _ = state
        remaining = [c for c in (0, 1, 2) if c not in cards]
        p = 1.0 / len(remaining)
        return [(c, p) for c in remaining]

    def is_terminal(self, state) -> bool:
        cards, history = state
        return len(cards) == 2 and history in _TERMINAL

    def current_player(self, state) -> int:
        _, history = state
        return len(history) % 2

    def legal_actions(self, state):
        return [PASS, BET]

    def infoset_key(self, state) -> str:
        cards, history = state
        return f"{cards[self.current_player(state)]}{history}"

    def apply(self, state, action):
        cards, history = state
        if self.is_chance(state):
            return (cards + (action,), history)
        return (cards, history + action)

    def utility_p0(self, state) -> float:
        cards, history = state
        c0, c1 = cards
        p0_wins = c0 > c1
        if history == "bp":
            return 1.0          # P1 folds to P0's bet
        if history == "pbp":
            return -1.0         # P0 folds to P1's bet
        if history == "pp":
            return 1.0 if p0_wins else -1.0           # showdown, ante only
        # 'bb' or 'pbb': showdown for the doubled pot
        return 2.0 if p0_wins else -2.0
