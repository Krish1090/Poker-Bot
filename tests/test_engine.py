"""Correctness checks for the decision engine. Run: python -m tests.test_engine"""
from __future__ import annotations

from engine.cards import parse_many
from engine.evaluator import (evaluate, rank5, category_name,
                              STRAIGHT_FLUSH, QUADS, FULL_HOUSE, FLUSH,
                              STRAIGHT, TWO_PAIR, PAIR, HIGH_CARD)
from engine.equity import equity, required_equity
from engine import PokerEngine, Spot
from engine.types import FOLD, CALL, RAISE, CHECK, ALL_IN

ok = 0
fail = 0


def check(name, cond):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}")


def approx(name, val, lo, hi):
    check(f"{name} (got {val:.3f}, want {lo}-{hi})", lo <= val <= hi)


def E(cards):
    return evaluate(parse_many(cards))


# ---- hand category ordering ------------------------------------------------
print("evaluator: categories & ordering")
check("royal=straight flush", E("As Ks Qs Js Ts")[0] == STRAIGHT_FLUSH)
check("quads", E("9c 9d 9h 9s 2c")[0] == QUADS)
check("full house", E("9c 9d 9h 2s 2c")[0] == FULL_HOUSE)
check("flush", E("As Ts 7s 4s 2s")[0] == FLUSH)
check("wheel straight", E("Ah 2d 3c 4s 5h")[0] == STRAIGHT)
check("wheel high is 5", E("Ah 2d 3c 4s 5h")[1] == 5)
check("broadway straight high is A", E("Ah Kd Qc Js Th")[1] == 14)
check("two pair", E("As Ah Kd Kc 2s")[0] == TWO_PAIR)
check("pair", E("As Ah Kd Qc 2s")[0] == PAIR)
check("high card", E("As Kd Qc Js 9h")[0] == HIGH_CARD)

# ordering relations
check("sf > quads", E("As Ks Qs Js Ts") > E("9c 9d 9h 9s 2c"))
check("quads > boat", E("9c 9d 9h 9s 2c") > E("9c 9d 9h 2s 2c"))
check("boat > flush", E("9c 9d 9h 2s 2c") > E("As Ts 7s 4s 2s"))
check("flush > straight", E("As Ts 7s 4s 2s") > E("Ah Kd Qc Js Th"))
check("straight > trips", E("Ah Kd Qc Js Th") > E("9c 9d 9h 2s 3c"))
check("AA kicker K > AA kicker Q", E("As Ah Kd 5c 2s") > E("Ac Ad Qd 5h 2c"))

# 7-card: picks best 5
print("evaluator: best-of-7")
check("7-card finds flush", E("As Ts 7s 4s 2s Kd Qc")[0] == FLUSH)
check("7-card finds boat", E("9c 9d 9h 2s 2c Ah Kd")[0] == FULL_HOUSE)

# ---- equity sanity ---------------------------------------------------------
print("equity: known spots")
approx("AA vs 1 random (preflop)", equity("As Ad", num_opponents=1, iters=4000, seed=1), 0.80, 0.88)
approx("72o vs 1 random (preflop)", equity("7c 2d", num_opponents=1, iters=4000, seed=1), 0.30, 0.40)
approx("AA vs 5 randoms (preflop)", equity("As Ad", num_opponents=5, iters=3000, seed=1), 0.43, 0.58)
approx("AKs vs 1 random", equity("As Ks", num_opponents=1, iters=4000, seed=1), 0.63, 0.70)
# made nut flush on the flop, huge vs one opp
approx("nut flush flop vs 1", equity("As Ks", ["Qs", "7s", "2h"], num_opponents=1, iters=3000, seed=1), 0.70, 0.95)
# dominated: AA crushed only if board gives opp nothing — set vs overpair
approx("set vs overpair-ish (random) flop", equity("7c 7d", ["7h", "Ks", "2c"], num_opponents=1, iters=3000, seed=1), 0.88, 0.99)

check("required_equity half-pot", abs(required_equity(100, 50) - (50/150)) < 1e-9)
check("required_equity no bet = 0", required_equity(100, 0) == 0.0)

# ---- policy behavior -------------------------------------------------------
print("policy: decisions")
eng = PokerEngine(seed=7)

# strong made hand facing a bet -> raise or at least call (not fold)
d = eng.decide(Spot(hero=["As", "Ks"], board=["Ah", "Kd", "2c"], pot=100,
                    to_call=40, num_opponents=1, hero_stack=900, big_blind=10))
check("two pair AK on AK2 not fold", d.action in (RAISE, CALL, ALL_IN))

# garbage facing a big bet -> fold
d = eng.decide(Spot(hero=["7c", "2d"], board=["Ah", "Kd", "Qc"], pot=100,
                    to_call=90, num_opponents=2, hero_stack=900, big_blind=10))
check("72o on AKQ vs big bet folds", d.action == FOLD)

# can check, weak hand -> check
d = eng.decide(Spot(hero=["7c", "2d"], board=["Ah", "Kd", "Qc"], pot=100,
                    to_call=0, num_opponents=2, hero_stack=900, big_blind=10))
check("weak hand checks when free", d.action == CHECK)

# nuts, can bet -> bet/raise
d = eng.decide(Spot(hero=["As", "Ks"], board=["Qs", "Js", "Ts"], pot=100,
                    to_call=0, num_opponents=1, hero_stack=900, big_blind=10))
check("royal flush bets", d.action in (RAISE, ALL_IN))
check("royal flush amount > 0", d.amount > 0)

# raise sizing never exceeds stack
d = eng.decide(Spot(hero=["As", "Ad"], board=[], pot=15, to_call=10,
                    num_opponents=1, hero_stack=50, big_blind=10))
check("amount capped by stack", d.amount <= 50)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
