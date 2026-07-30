"""Train and use a push/fold blueprint (the trained GTO strategy).

Training drives the external-sampling MCCFR loop directly (not MCCFRTrainer.train,
which finishes with a full-tree EV walk that's infeasible here — push/fold has
millions of board runouts). We just accumulate regrets via sampling and read the
average strategy from the info sets.

A `Blueprint` maps a live spot (role + hole cards) to action probabilities, so
the bot can query GTO play for short-stack jam/fold decisions.
"""
from __future__ import annotations

import json
from pathlib import Path

from cfr.mccfr import MCCFRTrainer
from engine.cards import parse_many
from .pushfold import PushFold, JAM, FOLD, CALL
from .canon import canonical

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "pushfold_blueprint.json"


class Blueprint:
    def __init__(self, strategy: dict, stack: float, meta: dict | None = None):
        self.strategy = strategy          # {infoset_key: {action: prob}}
        self.stack = stack
        self.meta = meta or {}

    # -- persistence -------------------------------------------------------
    def save(self, path=DEFAULT_PATH) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(
            {"stack": self.stack, "meta": self.meta, "strategy": self.strategy},
            indent=2))

    @classmethod
    def load(cls, path=DEFAULT_PATH) -> "Blueprint":
        d = json.loads(Path(path).read_text())
        return cls(d["strategy"], d["stack"], d.get("meta", {}))

    # -- lookup ------------------------------------------------------------
    def _key(self, role: str, hole) -> str:
        cards = parse_many(hole)
        c = canonical(cards[0], cards[1])
        return f"SB {c}" if role.upper() == "SB" else f"BB {c} v-jam"

    def action_probs(self, role: str, hole) -> dict:
        return self.strategy.get(self._key(role, hole), {})

    def best_action(self, role: str, hole) -> str:
        probs = self.action_probs(role, hole)
        if not probs:
            return FOLD
        return max(probs, key=probs.get)

    # -- summaries (for inspection / validation) --------------------------
    def jam_frequency(self) -> float:
        sb = [v.get(JAM, 0.0) for k, v in self.strategy.items() if k.startswith("SB ")]
        return sum(sb) / len(sb) if sb else 0.0

    def call_frequency(self) -> float:
        bb = [v.get(CALL, 0.0) for k, v in self.strategy.items() if k.startswith("BB ")]
        return sum(bb) / len(bb) if bb else 0.0


def train_pushfold(stack: float = 12.0, iterations: int = 2_000_000,
                   seed: int = 0) -> Blueprint:
    """Solve heads-up push/fold at the given effective stack via MCCFR."""
    game = PushFold(stack=stack)
    trainer = MCCFRTrainer(game, seed=seed)
    init = game.initial_state()
    for t in range(iterations):
        trainer._traverse(init, t & 1)
    return Blueprint(trainer.strategy_table(), stack,
                     {"iterations": iterations, "seed": seed,
                      "sb": game.sb, "bb": game.bb})
