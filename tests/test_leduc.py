"""Validate the Leduc Hold'em game by solving it with vanilla CFR.

Leduc is small enough to solve exactly. A correct game definition + the
unchanged CFRTrainer must converge so the average strategy is near-equilibrium:
exploitability well under 0.05 chips. Run: python -m tests.test_leduc
"""
from __future__ import annotations

from cfr import CFRTrainer
from cfr.leduc import LeducPoker
from cfr.exploitability import exploitability

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


# Leduc converges fast: vanilla CFR reaches exploitability ~0.003 by 5k iters.
# (Each iter is a full-tree traversal, ~30ms in pure Python, so we keep this
# modest; MCCFR would let us push far more iters per second.)
ITERATIONS = 5_000

print(f"training Leduc Hold'em ({ITERATIONS:,} iterations)...")
game = LeducPoker()
trainer = CFRTrainer(game)
value = trainer.train(ITERATIONS)
expl = exploitability(game, trainer)

print(f"game value (player 0) = {value:.5f}")
print(f"infosets discovered   = {len(trainer.nodes)}")
print(f"exploitability        = {expl:.5f} chips")

# Show a few representative infoset strategies (round-1 opening decisions).
print("\nsample strategies (round-1 opening, no board yet):")
strat = trainer.strategy_table()
for key in ("J|?|/", "Q|?|/", "K|?|/"):
    if key in strat:
        s = strat[key]
        print(f"   {key:>10}: check/call={s.get('c', 0):.3f} bet/raise={s.get('r', 0):.3f}")

print("\nsample strategies (round-1, facing a bet):")
for key in ("J|?|r/", "Q|?|r/", "K|?|r/"):
    if key in strat:
        s = strat[key]
        print(f"   {key:>10}: call={s.get('c', 0):.3f} raise={s.get('r', 0):.3f} fold={s.get('f', 0):.3f}")

print("\nchecks:")
check(f"exploitability < 0.05 (got {expl:.5f})", expl < 0.05)
# Sanity: the game is symmetric-ish; the value should be a small magnitude.
check(f"|game value| < 0.5 (got {value:.5f})", abs(value) < 0.5)
# A real tree was built (Leduc has hundreds of infosets, far more than Kuhn).
check(f"discovered many infosets (got {len(trainer.nodes)})", len(trainer.nodes) > 100)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
