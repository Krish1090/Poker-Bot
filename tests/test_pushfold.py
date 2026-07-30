"""Validate the heads-up push/fold NLHE solve against KNOWN Nash properties.

Push/fold equilibria are well-studied; we check the robust, stack-agnostic
structural facts plus the published frequency band for ~12bb. If these hold,
the card abstraction + bet abstraction + MCCFR blueprint pipeline is correct on
real hold'em. Run: python -m tests.test_pushfold
"""
from __future__ import annotations

from holdem.blueprint import train_pushfold
from holdem.pushfold import JAM, CALL

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


STACK = 12.0
ITERS = 300_000
print(f"solving heads-up push/fold at {STACK}bb ({ITERS:,} MCCFR iterations)...")
bp = train_pushfold(stack=STACK, iterations=ITERS, seed=1)

def sb_jam(h):
    return bp.action_probs("SB", h).get(JAM, 0.0)

def bb_call(h):
    return bp.action_probs("BB", h).get(CALL, 0.0)

jam_freq, call_freq = bp.jam_frequency(), bp.call_frequency()
print(f"SB jam frequency  = {jam_freq:.3f}")
print(f"BB call frequency = {call_freq:.3f}")
print("premium: SB jam  AA={:.2f} KK={:.2f} AKs={:.2f}".format(
    sb_jam("AsAd"), sb_jam("KsKh"), sb_jam("AsKs")))
print("trash:   SB jam  72o={:.2f} 32o={:.2f}".format(sb_jam("7h2c"), sb_jam("3h2c")))
print("BB call  AA={:.2f} 72o={:.2f}".format(bb_call("AsAd"), bb_call("7h2c")))

print("\nchecks:")
# extremes (robust to noise)
check("SB jams AA ~1", sb_jam("AsAd") > 0.95, f"got {sb_jam('AsAd'):.3f}")
check("SB jams KK ~1", sb_jam("KsKh") > 0.95, f"got {sb_jam('KsKh'):.3f}")
check("SB jams AKs ~1", sb_jam("AsKs") > 0.90, f"got {sb_jam('AsKs'):.3f}")
check("SB folds 72o (jam<0.15)", sb_jam("7h2c") < 0.15, f"got {sb_jam('7h2c'):.3f}")
check("BB calls AA ~1", bb_call("AsAd") > 0.95, f"got {bb_call('AsAd'):.3f}")
check("BB folds 72o (call<0.10)", bb_call("7h2c") < 0.10, f"got {bb_call('7h2c'):.3f}")

# frequency band for ~12bb (published Nash: SB ~55-60%, BB ~40%)
check("SB jam freq in [0.45,0.75]", 0.45 <= jam_freq <= 0.75, f"got {jam_freq:.3f}")
check("BB call freq in [0.30,0.55]", 0.30 <= call_freq <= 0.55, f"got {call_freq:.3f}")
check("BB calls tighter than SB jams", call_freq < jam_freq,
      f"call {call_freq:.3f} vs jam {jam_freq:.3f}")

# monotonicity: premium hands jam/call more than trash
prem_sb = (sb_jam("AsAd") + sb_jam("KsKh") + sb_jam("AsKs")) / 3
trash_sb = (sb_jam("7h2c") + sb_jam("3h2c") + sb_jam("8h3c")) / 3
check("SB premium jams >> trash", prem_sb > trash_sb + 0.5,
      f"prem {prem_sb:.3f} vs trash {trash_sb:.3f}")
prem_bb = (bb_call("AsAd") + bb_call("KsKh") + bb_call("QsQh")) / 3
trash_bb = (bb_call("7h2c") + bb_call("8h3c") + bb_call("9h4c")) / 3
check("BB premium calls >> trash", prem_bb > trash_bb + 0.5,
      f"prem {prem_bb:.3f} vs trash {trash_bb:.3f}")

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
