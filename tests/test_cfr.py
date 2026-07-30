"""Validate the CFR engine against Kuhn poker's KNOWN solution.

If these pass, the CFR implementation is correct: it converges to a Nash
equilibrium with the analytically-known game value (-1/18) and the textbook
strategy properties. Run: python -m tests.test_cfr
"""
from __future__ import annotations

from cfr import CFRTrainer
from cfr.kuhn import KuhnPoker

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


def near(name, val, target, tol):
    check(f"{name} ~= {target} (got {val:.4f}, tol {tol})", abs(val - target) <= tol)


print("training Kuhn poker (200k iterations)...")
trainer = CFRTrainer(KuhnPoker())
value = trainer.train(200_000)
strat = trainer.strategy_table()

def pbet(key):
    return strat[key]["b"]

print(f"game value (player 0) = {value:.5f}  (known: {-1/18:.5f})")
for k in sorted(strat):
    print(f"   {k:>4}: bet={strat[k]['b']:.3f} pass={strat[k]['p']:.3f}")

print("\nchecks:")
# 1) game value is the known -1/18
near("game value", value, -1 / 18, 0.01)

# 2) parameter-free equilibrium facts (player 1 facing a bet)
near("King facing bet always calls (2b)", pbet("2b"), 1.0, 0.03)
near("Jack facing bet always folds (0b)", pbet("0b"), 0.0, 0.03)
near("Queen facing bet calls 1/3 (1b)", pbet("1b"), 1 / 3, 0.06)

# 3) player 1 after a check
near("King bets when checked to (2p)", pbet("2p"), 1.0, 0.03)
near("Queen checks behind (1p)", pbet("1p"), 0.0, 0.03)
near("Jack bluffs 1/3 when checked to (0p)", pbet("0p"), 1 / 3, 0.06)

# 4) player 0 opening
near("Queen never opens (1)", pbet("1"), 0.0, 0.03)
near("Jack-fold after check-then-bet (0pb)", pbet("0pb"), 0.0, 0.03)
near("King-call after check-then-bet (2pb)", pbet("2pb"), 1.0, 0.03)

# 5) the structural relationship: P(bet|King) == 3 * P(bet|Jack)  (alpha family)
alpha = pbet("0")
check(f"P(bet|King)=3*alpha  (alpha={alpha:.3f}, 2={pbet('2'):.3f})",
      abs(pbet("2") - 3 * alpha) <= 0.04)
check(f"alpha in [0, 1/3]  (got {alpha:.3f})", -0.02 <= alpha <= 1 / 3 + 0.02)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
