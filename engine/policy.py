"""The decision policy: turn a Spot into a Decision.

Equity-based heuristic (not GTO, but plays sound, positionally-aware poker):
  1. Estimate hero equity via Monte Carlo.
  2. Compare to pot odds for fold/continue decisions (absolute, correct math).
  3. For aggression, use multiway-normalized strength = equity * (players),
     so "above average" scales with the number of opponents.
  4. Size value bets/raises by street and equity, capped by stack (-> all-in).

The CFR/GTO brain can later replace `decide()` behind the same signature
(Spot -> Decision) without touching the screen-reader or action layer.
"""
from __future__ import annotations

from .types import Spot, Decision, FOLD, CHECK, CALL, RAISE, ALL_IN
from .equity import equity as mc_equity, required_equity

# tunable thresholds (in multiway-normalized strength units; 1.0 == average)
VALUE_RAISE = 1.70   # raise for value at/above this strength
BET = 1.35           # bet when checked to, at/above this
POS_BONUS = 1.08     # in-position strength multiplier
FOLD_TOLERANCE = 0.02  # tiny slack below pot odds (implied odds)

# Monte Carlo iterations per street (more where it matters / is cheap)
ITERS = {"preflop": 1200, "flop": 1500, "turn": 2000, "river": 2500, "?": 1500}


def _street_base_frac(street: str) -> float:
    return {"flop": 0.6, "turn": 0.65, "river": 0.72}.get(street, 0.6)


def _value_total(spot: Spot, eq: float) -> float:
    """Total chips to commit for a value bet/raise (before stack cap)."""
    if spot.street == "preflop":
        # open ~3bb + 1bb per extra limper, and always a real raise over to_call
        total = (3 + max(0, spot.num_opponents - 1)) * spot.big_blind
        total = max(total, spot.to_call + 2 * spot.big_blind)
    else:
        frac = min(_street_base_frac(spot.street) + max(0.0, eq - 0.6) * 0.8, 1.1)
        increment = (spot.pot + spot.to_call) * frac
        total = spot.to_call + increment
    min_total = max(spot.min_raise, spot.to_call + spot.big_blind)
    return max(total, min_total)


def _cap_to_stack(total: float, spot: Spot):
    """Clamp a commit to the stack; flag all-in."""
    if total >= spot.hero_stack > 0:
        return spot.hero_stack, True
    return total, False


def decide(spot: Spot, iters: int | None = None, seed: int | None = None) -> Decision:
    n = iters or ITERS.get(spot.street, 1500)
    eq = mc_equity(spot.hero, spot.board, spot.num_opponents, iters=n, seed=seed)
    need = required_equity(spot.pot, spot.to_call)

    fair = 1.0 / (spot.num_opponents + 1)
    strength = (eq / fair) * (POS_BONUS if spot.in_position else 1.0)
    conf = max(0.4, min(1.0, abs(eq - need) * 2 + 0.5))

    def D(action, amount=0.0, why=""):
        return Decision(action=action, amount=round(amount, 2), equity=eq,
                        pot_odds=need, confidence=round(conf, 2), rationale=why)

    # ---- can check (no bet to call) ------------------------------------
    if spot.can_check:
        if strength >= BET:
            total, allin = _cap_to_stack(_value_total(spot, eq), spot)
            return D(ALL_IN if allin else RAISE, total,
                     f"{spot.street}: eq {eq:.0%} (str {strength:.2f}) - bet for value")
        return D(CHECK, 0.0,
                 f"{spot.street}: eq {eq:.0%} (str {strength:.2f}) - check, not strong enough to bet")

    # ---- facing a bet --------------------------------------------------
    # would calling put us all-in?
    if spot.to_call >= spot.hero_stack > 0:
        if eq >= need - FOLD_TOLERANCE:
            return D(CALL, spot.hero_stack,
                     f"call all-in: eq {eq:.0%} >= pot odds {need:.0%}")
        return D(FOLD, 0.0, f"fold: eq {eq:.0%} < pot odds {need:.0%} for stack-off")

    if eq < need - FOLD_TOLERANCE:
        return D(FOLD, 0.0,
                 f"{spot.street}: eq {eq:.0%} < pot odds {need:.0%} - fold")

    if strength >= VALUE_RAISE:
        total, allin = _cap_to_stack(_value_total(spot, eq), spot)
        return D(ALL_IN if allin else RAISE, total,
                 f"{spot.street}: eq {eq:.0%} (str {strength:.2f}) - raise for value")

    return D(CALL, spot.to_call,
             f"{spot.street}: eq {eq:.0%} >= pot odds {need:.0%} - call")
