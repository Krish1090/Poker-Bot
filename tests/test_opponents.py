"""Opponent model: stat accumulation, tendency classification, persistence."""
from __future__ import annotations

import os
import tempfile

from pokerbot.opponents import OpponentModel, TableModel

ok = fail = 0


def check(name, cond, detail=""):
    global ok, fail
    if cond:
        ok += 1
    else:
        fail += 1
        print(f"  FAIL: {name}  {detail}")


# -- sample gating: a tiny sample must NOT trigger strong reads ---------------
m = OpponentModel("x")
m.hands = 3
m.note_faced_bet(folded=True); m.note_faced_bet(folded=True)
check("not reliable with 3 hands", not m.reliable)
check("not 'foldy' on 2 observations", not m.foldy)

# -- foldy: folds to bets a lot ----------------------------------------------
foldy = OpponentModel("foldy")
foldy.hands = 30
for _ in range(18):
    foldy.note_faced_bet(folded=True)
for _ in range(2):
    foldy.note_faced_bet(folded=False)
check("foldy fold_to_bet > 0.62", foldy.fold_to_bet_rate > 0.62, f"{foldy.fold_to_bet_rate:.3f}")
check("foldy flagged foldy", foldy.foldy)
check("foldy not station", not foldy.station)

# -- station: never folds, passive -------------------------------------------
stn = OpponentModel("stn")
stn.hands = 30
for _ in range(20):
    stn.note_faced_bet(folded=False)
stn.note_faced_bet(folded=True)
for _ in range(12):
    stn.note_postflop(aggressive=False)
stn.note_postflop(aggressive=True)
check("station fold_to_bet < 0.30", stn.fold_to_bet_rate < 0.30, f"{stn.fold_to_bet_rate:.3f}")
check("station af < 1.2", stn.af < 1.2, f"{stn.af:.3f}")
check("station flagged", stn.station)
check("station not foldy", not stn.foldy)

# -- bluffy: high aggression or shown bluffs ---------------------------------
bluf = OpponentModel("bluf")
bluf.hands = 20
for _ in range(12):
    bluf.note_postflop(aggressive=True)
bluf.note_postflop(aggressive=False)
check("bluffy af > 2.8", bluf.af > 2.8, f"{bluf.af:.3f}")
check("bluffy flagged", bluf.bluffy)
bluf2 = OpponentModel("b2"); bluf2.hands = 20
bluf2.note_showdown(was_aggressor=True, hand_strength=0.2)
bluf2.note_showdown(was_aggressor=True, hand_strength=0.1)
check("two shown bluffs -> bluffy", bluf2.bluffy and bluf2.bluffs == 2)

# -- passive / limpy ---------------------------------------------------------
pas = OpponentModel("pas")
pas.hands = 40
for _ in range(20):
    pas.note_preflop(voluntary=True, raised=False, limped=True)
check("passive flagged", pas.passive, f"pfr={pas.pfr_rate:.3f} limp={pas.limp_rate:.3f}")

# -- table aggregate + persistence -------------------------------------------
table = TableModel()
table.players["foldy"] = foldy
table.players["pas"] = pas
prof = table.profile(["foldy", "pas"])
check("profile mostly_foldy", prof.mostly_foldy)
check("profile avg_pfr low (passive)", prof.avg_pfr < 0.12)

path = os.path.join(tempfile.gettempdir(), "opp_rt.json")
table.save(path)
loaded = TableModel.load(path)
check("persistence round-trips foldy stat",
      loaded.get("foldy").folds_to_bet == foldy.folds_to_bet)
check("persistence keeps tendency", loaded.get("foldy").foldy)

print(f"\n{ok} passed, {fail} failed")
raise SystemExit(1 if fail else 0)
