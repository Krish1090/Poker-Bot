"""Counterfactual Regret Minimization (CFR) — the real GTO engine.

This is game-agnostic vanilla CFR for 2-player zero-sum games with chance
nodes. A `Game` plugs in by implementing the small interface below; the trainer
finds a Nash-equilibrium strategy by self-play + regret matching.

Why this design:
  * Correctness first. The same algorithm Pluribus/Libratus build on, but
    written so it can be VALIDATED on a solved game (Kuhn poker) before we
    trust it on anything bigger.
  * Generic core. Kuhn now; Leduc and abstracted NLHE later reuse this trainer
    unchanged — they just supply a different Game.

Utilities are always expressed from PLAYER 0's perspective (zero-sum, so
player 1's utility is the negation).
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class Game(ABC):
    """A 2-player zero-sum extensive-form game with chance nodes.

    A `state` is any hashable/opaque object the game defines. The trainer only
    calls these methods; it never inspects state internals.
    """

    @abstractmethod
    def initial_state(self): ...

    @abstractmethod
    def is_terminal(self, state) -> bool: ...

    @abstractmethod
    def utility_p0(self, state) -> float:
        """Terminal utility to player 0 (net chips)."""

    @abstractmethod
    def is_chance(self, state) -> bool: ...

    @abstractmethod
    def chance_outcomes(self, state) -> list[tuple[object, float]]:
        """[(action, probability), ...] summing to 1 at a chance node."""

    @abstractmethod
    def current_player(self, state) -> int:
        """0 or 1, at a decision node."""

    @abstractmethod
    def legal_actions(self, state) -> list: ...

    @abstractmethod
    def infoset_key(self, state) -> str:
        """Key identifying what the ACTING player knows (their card + public
        history). All states sharing a key are indistinguishable to them."""

    @abstractmethod
    def apply(self, state, action): ...


class InfoSet:
    """Regret + average-strategy accumulators for one information set."""

    __slots__ = ("actions", "regret_sum", "strategy_sum")

    def __init__(self, actions):
        self.actions = actions
        n = len(actions)
        self.regret_sum = [0.0] * n
        self.strategy_sum = [0.0] * n

    def strategy(self) -> list[float]:
        """Current strategy via regret matching (positive regrets, normalized)."""
        pos = [r if r > 0 else 0.0 for r in self.regret_sum]
        total = sum(pos)
        n = len(self.actions)
        if total > 0:
            return [p / total for p in pos]
        return [1.0 / n] * n

    def average_strategy(self, eps: float = 1e-9) -> list[float]:
        """The converged equilibrium strategy (time-average)."""
        total = sum(self.strategy_sum)
        n = len(self.actions)
        if total > eps:
            return [s / total for s in self.strategy_sum]
        return [1.0 / n] * n


class CFRTrainer:
    def __init__(self, game: Game):
        self.game = game
        self.nodes: dict[str, InfoSet] = {}

    def _node(self, key: str, actions) -> InfoSet:
        node = self.nodes.get(key)
        if node is None:
            node = self.nodes[key] = InfoSet(actions)
        return node

    def _cfr(self, state, reach) -> float:
        """Recurse, returning expected utility to player 0.
        reach = [reach_p0, reach_p1, reach_chance]."""
        g = self.game
        if g.is_terminal(state):
            return g.utility_p0(state)

        if g.is_chance(state):
            value = 0.0
            for action, prob in g.chance_outcomes(state):
                nr = [reach[0], reach[1], reach[2] * prob]
                value += prob * self._cfr(g.apply(state, action), nr)
            return value

        player = g.current_player(state)
        actions = g.legal_actions(state)
        node = self._node(g.infoset_key(state), actions)
        strat = node.strategy()

        action_util = [0.0] * len(actions)
        node_util = 0.0
        for i, action in enumerate(actions):
            nr = reach[:]
            nr[player] *= strat[i]
            action_util[i] = self._cfr(g.apply(state, action), nr)
            node_util += strat[i] * action_util[i]

        # counterfactual reach = everyone-but-the-acting-player (opp * chance)
        cf_reach = reach[2] * reach[1 - player]
        sign = 1.0 if player == 0 else -1.0  # acting player's utility sign
        for i in range(len(actions)):
            regret = sign * (action_util[i] - node_util)
            node.regret_sum[i] += cf_reach * regret
            node.strategy_sum[i] += reach[player] * strat[i]
        return node_util

    def train(self, iterations: int) -> float:
        """Run CFR. Returns the game value (player 0) under the AVERAGE
        strategy, computed after training for an accurate number."""
        for _ in range(iterations):
            self._cfr(self.game.initial_state(), [1.0, 1.0, 1.0])
        return self.game_value()

    # -- evaluation of the solved (average) strategy ----------------------
    def game_value(self) -> float:
        return self._expected_value(self.game.initial_state())

    def _expected_value(self, state) -> float:
        g = self.game
        if g.is_terminal(state):
            return g.utility_p0(state)
        if g.is_chance(state):
            return sum(p * self._expected_value(g.apply(state, a))
                       for a, p in g.chance_outcomes(state))
        actions = g.legal_actions(state)
        node = self.nodes.get(g.infoset_key(state))
        avg = node.average_strategy() if node else [1.0 / len(actions)] * len(actions)
        return sum(avg[i] * self._expected_value(g.apply(state, a))
                   for i, a in enumerate(actions))

    def strategy_table(self) -> dict[str, dict[str, float]]:
        """infoset_key -> {action: probability} under the average strategy."""
        out = {}
        for key, node in sorted(self.nodes.items()):
            avg = node.average_strategy()
            out[key] = {a: round(avg[i], 4) for i, a in enumerate(node.actions)}
        return out
