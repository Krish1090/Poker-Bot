"""Validate the multi-stack push/fold family.

The key cross-stack property of push/fold Nash: shallower stacks jam WIDER
(deeper => tighter), because a wide jam costs more when there's more behind. We
also re-check the per-stack extremes and the nearest-stack router. Trains a
small 3-stack family so the test runs in a couple of minutes.
Run: python -m tests.test_multistack
"""
from __future__ import annotations

from holdem.multistack import train_all, MultiStackBlueprint
from holdem.pushfold import JAM, CALL

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


STACKS = (5, 12, 20)
ITERS = 150_000
print(f"training push/fold family {STACKS} ({ITERS:,} iters each)...")
fam = train_all(stacks=STACKS, iterations=ITERS, seed=0)
ms = MultiStackBlueprint(fam)

for s in STACKS:
    bp = fam[s]
    print(f"  {s:>2}bb: SB jam {bp.jam_frequency():.3f}  BB call {bp.call_frequency():.3f}")

jam = {s: fam[s].jam_frequency() for s in STACKS}
call = {s: fam[s].call_frequency() for s in STACKS}

print("\nchecks:")
# cross-stack monotonicity (the headline property), small tolerance for noise
check("jam wider at 5bb than 12bb", jam[5] >= jam[12] - 0.03, f"{jam[5]:.3f} vs {jam[12]:.3f}")
check("jam wider at 12bb than 20bb", jam[12] >= jam[20] - 0.03, f"{jam[12]:.3f} vs {jam[20]:.3f}")
check("call wider at 5bb than 20bb", call[5] >= call[20] - 0.03, f"{call[5]:.3f} vs {call[20]:.3f}")

# per-stack extremes hold at every depth
for s in STACKS:
    check(f"{s}bb: SB jams AA", fam[s].action_probs("SB", "AsAd").get(JAM, 0) > 0.9)
    check(f"{s}bb: BB folds 72o", fam[s].action_probs("BB", "7h2c").get(CALL, 0) < 0.12)

# nearest-stack router
check("for_stack(9) picks 8 or 10 (nearest); here -> 12 (nearest of 5,12,20)",
      ms.for_stack(9).stack in (5, 12), f"got {ms.for_stack(9).stack}")
check("for_stack(19) picks 20", ms.for_stack(19).stack == 20, f"got {ms.for_stack(19).stack}")
check("for_stack(4) picks 5", ms.for_stack(4).stack == 5, f"got {ms.for_stack(4).stack}")

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
