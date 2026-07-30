"""A first postflop BET-SIZE abstraction, solved exactly with CFR.

Full postflop NLHE is intractable to solve directly, so this is the standard
shape of the real thing at a size we can VERIFY: one betting street, heads-up,
with hand strength reduced to K buckets and bet sizes reduced to a small menu
(check, half-pot, pot, plus one pot-sized raise). Buckets are the chance
distribution, so the whole tree is finite and exploitability is computable —
which is how we prove the bet-size abstraction is solved correctly.

This demonstrates the two abstractions that scale CFR to real poker:
  * card abstraction  -> K strength buckets (here uniform; a real version buckets
    by equity via engine.equity)
  * action/bet abstraction -> a discrete menu of bet sizes instead of every chip

Players: 0 = out of position (acts first), 1 = in position. Pot starts at `pot`
(dead money, contributed equally). Higher bucket wins at showdown; ties split.
Net chips are from player 0's perspective.

State = (buckets, history, c0, c1): buckets dealt by chance (2 steps); history is
the action string; c0/c1 are each player's chips committed THIS street.
"""
from __future__ import annotations

from cfr.core import Game

CHECK, BET_HALF, BET_POT, CALL, RAISE, FOLD = "x", "h", "p", "c", "r", "f"
EPS = 1e-9


class PostflopBuckets(Game):
    def __init__(self, buckets: int = 5, pot: float = 2.0, raise_cap: int = 1):
        self.K = buckets
        self.pot = pot
        self.raise_cap = raise_cap

    # -- structure ---------------------------------------------------------
    def initial_state(self):
        return ((), "", 0.0, 0.0)

    def is_chance(self, state) -> bool:
        buckets, _, _, _ = state
        return len(buckets) < 2

    def chance_outcomes(self, state):
        p = 1.0 / self.K
        return [(b, p) for b in range(self.K)]

    def current_player(self, state) -> int:
        _, history, _, _ = state
        return len(history) % 2          # p0 acts first, then strict alternation

    def _to_call(self, state) -> float:
        _, _, c0, c1 = state
        actor = self.current_player(state)
        owed = max(c0, c1) - (c0 if actor == 0 else c1)
        return max(0.0, owed)

    def legal_actions(self, state):
        _, history, _, _ = state
        if self._to_call(state) <= EPS:
            return [CHECK, BET_HALF, BET_POT]
        if history.count(RAISE) >= self.raise_cap:
            return [FOLD, CALL]
        return [FOLD, CALL, RAISE]

    def is_terminal(self, state) -> bool:
        buckets, history, _, _ = state
        if len(buckets) < 2 or not history:
            return False
        if history[-1] in (FOLD, CALL):
            return True
        return history == CHECK + CHECK     # both checked

    def infoset_key(self, state) -> str:
        buckets, history, _, _ = state
        actor = self.current_player(state)
        return f"P{actor} b{buckets[actor]} h:{history or '/'}"

    def apply(self, state, action):
        buckets, history, c0, c1 = state
        if self.is_chance(state):
            return (buckets + (action,), history, c0, c1)
        actor = self.current_player(state)
        own = c0 if actor == 0 else c1
        cur_pot = self.pot + c0 + c1
        to_call = self._to_call(state)
        if action == CHECK or action == FOLD:
            add = 0.0
        elif action == BET_HALF:
            add = 0.5 * cur_pot
        elif action == BET_POT:
            add = 1.0 * cur_pot
        elif action == CALL:
            add = to_call
        elif action == RAISE:                      # call, then a pot-sized raise
            add = to_call + (cur_pot + to_call)
        else:
            raise ValueError(action)
        own += add
        nc0, nc1 = (own, c1) if actor == 0 else (c0, own)
        return (buckets, history + action, nc0, nc1)

    # -- payoffs (player 0) ------------------------------------------------
    def utility_p0(self, state) -> float:
        buckets, history, c0, c1 = state
        P = self.pot
        if history[-1] == FOLD:
            folder = (len(history) - 1) % 2
            return -(P / 2 + c0) if folder == 0 else (P / 2 + c1)
        # showdown (call closed the action, or check-check)
        b0, b1 = buckets
        if b0 > b1:
            return P / 2 + c1
        if b0 < b1:
            return -(P / 2 + c0)
        return 0.0
