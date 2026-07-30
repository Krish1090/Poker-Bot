"""Monte Carlo CFR — external-sampling variant (Lanctot et al. 2009).

Why this exists alongside vanilla `CFRTrainer`:
  * Vanilla CFR walks the WHOLE game tree every iteration. That's fine for Kuhn
    (a few dozen nodes) but explodes for Leduc / abstracted NLHE.
  * External-sampling MCCFR samples chance and the OPPONENT's actions, only
    fully expanding the *traverser's* decision nodes. Each iteration is cheap
    and touches a thin slice of the tree, so it scales to games where a full
    sweep is impossible — the path toward NLHE.

The trade-off: each iteration is far cheaper but noisier, so MCCFR needs many
more iterations than vanilla CFR to converge. The equilibrium it converges to
is identical (it's an unbiased estimator of the same counterfactual values).

How external sampling works (per iteration, for a fixed `traverser`):
  * Terminal node      -> return utility from the TRAVERSER's perspective.
  * Chance node        -> sample ONE outcome by its probability, recurse.
  * Opponent node      -> sample ONE action from the opponent's current
                          regret-matching strategy, recurse. The opponent's
                          average-strategy is accumulated here (their actions
                          are reached via sampling, so each visit contributes a
                          uniform weight of 1 — the sampling frequency already
                          encodes their reach probability).
  * Traverser node     -> recurse into ALL actions, get each action value,
                          form the strategy-weighted node value, and bank the
                          regret (action_value - node_value) for each action.
                          No explicit reach weighting: external sampling makes
                          the opponent's-and-chance reach an unbiased part of
                          the samples, and the traverser's own reach is 1 along
                          the single sampled-into path being expanded.

Utilities here are kept from the TRAVERSER's perspective (not always player 0)
because regrets and the values they're built from must be in the acting
player's own currency. We convert to/from player-0 utility at the leaves.
"""
from __future__ import annotations

import random

from .core import Game, InfoSet


class MCCFRTrainer:
    """External-sampling Monte Carlo CFR trainer.

    Reuses `InfoSet` from the vanilla engine so the solved tables are directly
    comparable. `.nodes` maps infoset_key -> InfoSet exactly as in CFRTrainer.
    """

    def __init__(self, game: Game, seed: int | None = None):
        self.game = game
        self.nodes: dict[str, InfoSet] = {}
        # A dedicated RNG keeps sampling reproducible without disturbing the
        # global random state the caller might rely on elsewhere.
        self._rng = random.Random(seed)

    def _node(self, key: str, actions) -> InfoSet:
        node = self.nodes.get(key)
        if node is None:
            node = self.nodes[key] = InfoSet(actions)
        return node

    @staticmethod
    def _sample(probs: list[float], rng: random.Random) -> int:
        """Sample an index from a probability vector. Robust to tiny rounding
        drift (falls through to the last index if the cumulative sum just
        undershoots the drawn uniform)."""
        r = rng.random()
        acc = 0.0
        for i, p in enumerate(probs):
            acc += p
            if r < acc:
                return i
        return len(probs) - 1

    def _traverse(self, state, traverser: int) -> float:
        """Recurse, returning the sampled counterfactual value to `traverser`.

        Regrets/strategy are updated in place. Returns utility from the
        TRAVERSER's perspective (so player 1 sees the negation of player-0
        utility at the leaves)."""
        g = self.game

        if g.is_terminal(state):
            u0 = g.utility_p0(state)
            return u0 if traverser == 0 else -u0

        if g.is_chance(state):
            outcomes = g.chance_outcomes(state)
            idx = self._sample([p for _, p in outcomes], self._rng)
            action = outcomes[idx][0]
            return self._traverse(g.apply(state, action), traverser)

        player = g.current_player(state)
        actions = g.legal_actions(state)
        node = self._node(g.infoset_key(state), actions)
        strat = node.strategy()

        if player == traverser:
            # Expand ALL actions: we need each action's counterfactual value to
            # compute regrets. The recursion below already carries the sampled
            # opponent/chance reach, so no explicit reach factor is required.
            action_util = [0.0] * len(actions)
            node_util = 0.0
            for i, action in enumerate(actions):
                action_util[i] = self._traverse(g.apply(state, action), traverser)
                node_util += strat[i] * action_util[i]
            # Sampled counterfactual regret: in external sampling the term
            # weighting is folded into the sampling, so we accumulate the bare
            # (action_value - node_value) per the Lanctot et al. (2009) update.
            for i in range(len(actions)):
                node.regret_sum[i] += action_util[i] - node_util
            return node_util

        # Opponent node: sample a single action from their strategy and recurse.
        # Accumulate their average-strategy here. Because the action that LEADS
        # to this node was itself sampled with the opponent's strategy
        # probabilities, the empirical visit counts already approximate the
        # opponent's reach — so each visit adds the strategy with unit weight.
        for i in range(len(actions)):
            node.strategy_sum[i] += strat[i]
        idx = self._sample(strat, self._rng)
        action = actions[idx]
        return self._traverse(g.apply(state, action), traverser)

    def train(self, iterations: int) -> float:
        """Run external-sampling MCCFR, alternating the traverser each
        iteration so both players' regrets/strategies get updated. Returns the
        game value (player 0) under the converged AVERAGE strategy."""
        for t in range(iterations):
            traverser = t & 1  # alternate 0,1,0,1,...
            self._traverse(self.game.initial_state(), traverser)
        return self.game_value()

    # -- evaluation of the solved (average) strategy ----------------------
    # Mirrors CFRTrainer's exact-EV pass: a full tree walk reading each
    # infoset's average_strategy(). The traversal is exact (no sampling) so the
    # reported game value is a clean number, not a Monte Carlo estimate.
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
