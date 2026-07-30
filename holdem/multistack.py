"""Multi-stack push/fold blueprints.

A single push/fold blueprint is solved for ONE effective stack. But real
short-stack play depends heavily on the stack: at 5bb you jam almost any two
cards, while at 20bb the jamming range tightens sharply (a wide jam is too
expensive when there's that much behind). So a live bot needs a *family* of
blueprints indexed by effective stack, and a way to pick the right one for the
spot it's actually in.

This module trains one `Blueprint` per stack (reusing `train_pushfold`
unchanged), persists each to its own JSON file, and exposes a
`MultiStackBlueprint` that loads the whole family and delegates lookups to the
NEAREST trained stack. "Nearest" (rather than interpolating) keeps the live
query a pure table read of a strategy CFR actually converged to — no synthetic
in-between strategy that was never solved.

The per-stack `Blueprint` API is left completely intact; this is a thin index
on top of it.
"""
from __future__ import annotations

from pathlib import Path

from .blueprint import Blueprint, train_pushfold

# Default location for the per-stack JSON files, e.g. config/pushfold/10bb.json.
DEFAULT_DIR = Path(__file__).resolve().parent.parent / "config" / "pushfold"

# The standard short-stack grid. These are the spots that actually arise in
# heads-up/late-tournament play; deeper than ~20bb push/fold stops being the
# right abstraction (postflop play dominates), so the grid tops out there.
DEFAULT_STACKS = (5, 8, 10, 12, 15, 20)


def _path_for(stack: float, directory: Path) -> Path:
    """File path for a given stack. Integer stacks get clean names (10bb.json);
    fractional stacks keep the decimal so they round-trip uniquely."""
    s = int(stack) if float(stack).is_integer() else stack
    return Path(directory) / f"{s}bb.json"


def train_all(stacks=DEFAULT_STACKS, iterations: int = 400_000,
              seed: int = 0, directory=DEFAULT_DIR) -> dict:
    """Train one push/fold blueprint per effective stack and save each to disk.

    Each stack is solved independently with the existing MCCFR pipeline. They
    share the same `seed` so the only difference between solves is the stack
    depth itself — making the cross-stack comparison (deeper => tighter) a clean
    apples-to-apples check rather than a seed artifact.

    Returns {stack: Blueprint} for the trained family (also written to disk).
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    out: dict[float, Blueprint] = {}
    for stack in stacks:
        bp = train_pushfold(stack=stack, iterations=iterations, seed=seed)
        bp.save(_path_for(stack, directory))
        out[stack] = bp
    return out


class MultiStackBlueprint:
    """A family of push/fold blueprints indexed by effective stack.

    Loads every saved per-stack blueprint and routes each live query to the
    blueprint whose trained stack is nearest the spot's effective stack.
    """

    def __init__(self, blueprints: dict):
        if not blueprints:
            raise ValueError("MultiStackBlueprint needs at least one blueprint")
        # Keyed by stack (float). Keep a sorted stack list for nearest lookup.
        self.blueprints: dict[float, Blueprint] = {
            float(s): bp for s, bp in blueprints.items()}
        self.stacks = sorted(self.blueprints)

    # -- construction ------------------------------------------------------
    @classmethod
    def load(cls, directory=DEFAULT_DIR) -> "MultiStackBlueprint":
        """Load all `{stack}bb.json` blueprints from a directory."""
        directory = Path(directory)
        blueprints: dict[float, Blueprint] = {}
        for path in sorted(directory.glob("*bb.json")):
            bp = Blueprint.load(path)
            blueprints[float(bp.stack)] = bp
        if not blueprints:
            raise FileNotFoundError(
                f"no *bb.json blueprints found in {directory}")
        return cls(blueprints)

    # -- routing -----------------------------------------------------------
    def for_stack(self, eff_bb: float) -> Blueprint:
        """Return the trained blueprint for the stack NEAREST `eff_bb`.

        On an exact tie (e.g. 9bb between 8 and 10) we pick the deeper stack;
        deeper => tighter is the safer error to make than jamming too wide.
        """
        eff = float(eff_bb)
        # min by (distance, -stack): smallest distance wins; ties break to the
        # larger stack via the negated secondary key.
        return self.blueprints[
            min(self.stacks, key=lambda s: (abs(s - eff), -s))]

    # -- delegated lookups (mirror the Blueprint API) ----------------------
    def action_probs(self, role: str, hole, eff_bb: float) -> dict:
        return self.for_stack(eff_bb).action_probs(role, hole)

    def best_action(self, role: str, hole, eff_bb: float) -> str:
        return self.for_stack(eff_bb).best_action(role, hole)
