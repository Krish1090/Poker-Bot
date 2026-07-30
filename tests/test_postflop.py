"""Validate the postflop bet-size abstraction: CFR must solve it to ~0 exploitability.

Buckets-as-chance makes the tree finite, so we can compute exact exploitability
and prove the bet-size abstraction is solved correctly. Run:
    python -m tests.test_postflop
"""
from __future__ import annotations

from cfr import CFRTrainer, exploitability
from holdem.postflop import PostflopBuckets, BET_HALF, BET_POT, RAISE, FOLD, CHECK

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


K = 5
ITERS = 60_000
print(f"solving postflop bet-size abstraction (K={K} buckets, {ITERS:,} CFR iters)...")
game = PostflopBuckets(buckets=K)
trainer = CFRTrainer(game)
trainer.train(ITERS)
expl = exploitability(game, trainer)
strat = trainer.strategy_table()

print(f"infosets   = {len(trainer.nodes)}")
print(f"exploitability = {expl:.5f}")

# aggression as the first actor (P0, no action yet): nuts bet more than air
def open_aggro(bucket):
    s = strat.get(f"P0 b{bucket} h:/", {})
    return s.get(BET_HALF, 0) + s.get(BET_POT, 0)

nuts, air = open_aggro(K - 1), open_aggro(0)
print(f"P0 open-bet freq: nuts(b{K-1})={nuts:.3f}  air(b0)={air:.3f}")

# folding to a pot bet: air folds more than nuts (key: 'P1 b{b} h:p')
def fold_vs_bet(bucket):
    return strat.get(f"P1 b{bucket} h:p", {}).get(FOLD, 0)

print(f"P1 fold-vs-pot:   air(b0)={fold_vs_bet(0):.3f}  nuts(b{K-1})={fold_vs_bet(K-1):.3f}")

print("\nchecks:")
# exploitability is provably >= 0; require it small AND non-negative
check(f"exploitability in [0, 0.02) (got {expl:.5f})", -1e-6 <= expl < 0.02)
check("a real tree was built (>40 infosets)", len(trainer.nodes) > 40)
check("nuts bet more than air (open)", nuts > air)
check("air folds to a pot bet more than nuts", fold_vs_bet(0) > fold_vs_bet(K - 1))
check("nuts (almost) never folds to a bet", fold_vs_bet(K - 1) < 0.15)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
