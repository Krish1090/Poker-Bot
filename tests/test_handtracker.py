"""HandTracker: reconstruct opponent actions from a synthetic frame sequence."""
from __future__ import annotations

from pokerbot.state import GameState, SeatState
from pokerbot.opponents import TableModel
from pokerbot.handtracker import HandTracker

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


def frame(board, s0, s1, s2):
    """s = (bet, active) per seat; hero is seat 0."""
    return GameState(
        hero_cards=["As", "Kd"], board=list(board),
        seats=[SeatState(0, stack=100, bet=s0[0], active=s0[1]),
               SeatState(1, stack=100, bet=s1[0], active=s1[1]),
               SeatState(2, stack=100, bet=s2[0], active=s2[1])])


table = TableModel()
tr = HandTracker(table, hero_seat=0, big_blind=1.0)

# preflop: both opponents limp (bet = 1 BB)
tr.update(frame([], (0, True), (1, True), (1, True)))
# flop: bets reset; this transition classifies the preflop lines
tr.update(frame(["2c", "3d", "4h"], (0, True), (0, True), (0, True)))
# flop action: seat1 bets, seat2 still to act
tr.update(frame(["2c", "3d", "4h"], (0, True), (4, True), (0, True)))
# seat2 folds facing the bet
tr.update(frame(["2c", "3d", "4h"], (0, True), (4, True), (0, False)))

s1 = table.get("seat1")
s2 = table.get("seat2")
print(f"seat1: hands={s1.hands} limp={s1.limp} vpip={s1.vpip} aggr={s1.bets_raises}")
print(f"seat2: hands={s2.hands} bets_faced={s2.bets_faced} folds_to_bet={s2.folds_to_bet}")

print("\nchecks:")
check("hand counted for both", s1.hands == 1 and s2.hands == 1)
check("seat1 limp classified", s1.limp == 1 and s1.vpip == 1)
check("seat1 bet seen as aggression", s1.bets_raises == 1)
check("seat2 limp classified", s2.limp == 1)
check("seat2 fold-to-bet recorded", s2.bets_faced == 1 and s2.folds_to_bet == 1)
check("seat1 derived af aggressive", s1.af > 1.0)

# a new hand (hero cards change) increments hands again
tr2 = HandTracker(table, hero_seat=0, big_blind=1.0)
tr2.sig = ("As", "Kd")  # pretend previous
tr2.update(GameState(hero_cards=["Qs", "Qd"], board=[],
                     seats=[SeatState(0, bet=0, active=True),
                            SeatState(1, bet=1, active=True),
                            SeatState(2, bet=0, active=False)]))
check("new hand only counts live seats", table.get("seat1").hands == 2
      and table.get("seat2").hands == 1)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
