"""Bridge: scraped GameState -> engine Spot -> Decision.

This is the integration seam. The engine stays pixel-agnostic; this adapter
(on the bot side) translates what the screen-reader sees into the normalized
Spot the engine wants, then asks the engine what to do.

Some Spot fields aren't captured by the current scraper yet -- they're marked
TODO and use safe defaults so the engine still runs. Filling them in is the
remaining integration work:
  * to_call       -> derived from seat bets here (max bet - hero's bet)
  * num_opponents -> seats with a non-busted stack, minus hero  (rough)
  * in_position   -> needs dealer-button detection (TODO)
  * min_raise     -> needs the table's min-raise rule (TODO; BB-based default)
"""
from __future__ import annotations

import random

from engine import PokerEngine, Spot, Decision
from engine.types import FOLD, CALL, ALL_IN
from .state import GameState
from .opponents import TableModel
from . import exploit as _exploit

try:
    from holdem.blueprint import Blueprint, DEFAULT_PATH as _BP_PATH
    from holdem.multistack import MultiStackBlueprint, DEFAULT_DIR as _BP_DIR
except Exception:  # holdem package optional
    Blueprint = None
    MultiStackBlueprint = None
    _BP_PATH = None
    _BP_DIR = None


def spot_from_state(gs: GameState, *, big_blind: float = 1.0,
                    hero_seat: int = 0, in_position: bool | None = None) -> Spot:
    hero = gs.seats[hero_seat] if hero_seat < len(gs.seats) else None
    hero_bet = (hero.bet or 0.0) if hero else 0.0
    hero_stack = (hero.stack or 0.0) if hero else 0.0

    bets = [s.bet or 0.0 for s in gs.seats]
    highest_bet = max(bets) if bets else 0.0
    to_call = max(0.0, highest_bet - hero_bet)

    # live opponents from active-seat detection (card-backs present + has chips)
    num_opponents = max(1, gs.active_opponents(hero_seat))

    # position from the dealer button: in heads-up the button acts last postflop
    # (exact); multiway it's a reasonable "are we late?" proxy. Caller may override.
    if in_position is None:
        in_position = (gs.dealer_seat == hero_seat) if gs.dealer_seat is not None else True

    # min legal total raise: at least one big blind over the current bet
    min_raise = highest_bet + big_blind

    return Spot(
        hero=list(gs.hero_cards),
        board=list(gs.board),
        pot=gs.pot or 0.0,
        to_call=to_call,
        num_opponents=num_opponents,
        hero_stack=hero_stack,
        big_blind=big_blind,
        min_raise=min_raise,
        in_position=in_position,
    )


class Brain:
    """What the bot calls each turn: GameState in, Decision out.

    Strategy routing:
      * Short-stack heads-up preflop -> the trained GTO push/fold BLUEPRINT
        (cfr-solved, exact equilibrium for that subgame), when available.
      * Everything else -> the equity-based heuristic engine.
    This is exactly how a blueprint replaces the heuristic where it's been
    solved; more subgames get routed to GTO as we train them.
    """

    def __init__(self, big_blind: float = 1.0, min_confidence: float = 0.3,
                 seed: int | None = None, use_blueprint: bool = True,
                 pushfold_max_bb: float = 14.0,
                 table: TableModel | None = None,
                 exploit_cfg: "_exploit.ExploitConfig | None" = None,
                 seat_names: dict | None = None):
        self.engine = PokerEngine(seed=seed)
        self.big_blind = big_blind
        self.min_confidence = min_confidence
        self.pushfold_max_bb = pushfold_max_bb
        # opponent modeling / exploitation (optional; off if no table supplied)
        self.table = table
        self.exploit_cfg = exploit_cfg or _exploit.ExploitConfig()
        self.seat_names = seat_names or {}
        self.rng = random.Random(seed)
        self.blueprint = None       # single-stack fallback
        self.multistack = None      # family indexed by effective stack
        if use_blueprint and MultiStackBlueprint is not None and _BP_DIR and _BP_DIR.exists():
            try:
                self.multistack = MultiStackBlueprint.load(_BP_DIR)
            except Exception:
                self.multistack = None
        if self.multistack is None and Blueprint is not None and _BP_PATH and _BP_PATH.exists():
            try:
                self.blueprint = Blueprint.load(_BP_PATH)
            except Exception:
                self.blueprint = None

    def decide(self, gs: GameState, **kw) -> Decision:
        spot = spot_from_state(gs, big_blind=self.big_blind, **kw)

        # low read confidence: never act on a shaky scrape
        if gs.confidence < self.min_confidence:
            safe = "check" if spot.can_check else FOLD
            return Decision(action=safe, amount=0.0, confidence=gs.confidence,
                            rationale=f"low read confidence ({gs.confidence:.0%}) -> {safe}")

        # short-stack GTO push/fold stays pure (already game-theory-optimal)
        gto = self._pushfold_decision(spot)
        if gto is not None:
            return gto

        d = self.engine.decide(spot)
        # exploit opponent tendencies when we have a model of them
        if self.table is not None and self.exploit_cfg.enabled:
            hero_seat = kw.get("hero_seat", 0)
            names = [self._name(i) for i, s in enumerate(gs.seats)
                     if i != hero_seat and s.active]
            profile = self.table.profile(names)
            d = _exploit.adjust(d, gs, spot, profile, self.rng,
                                self.exploit_cfg, hero_seat)
        return d

    def _name(self, seat: int) -> str:
        return self.seat_names.get(seat, f"seat{seat}")

    # -- GTO blueprint routing --------------------------------------------
    def _active_blueprint(self, eff_bb: float):
        """The push/fold blueprint to use for this effective stack: nearest from
        the multi-stack family, else the single-stack fallback."""
        if self.multistack is not None:
            return self.multistack.for_stack(eff_bb)
        return self.blueprint

    def _is_pushfold_spot(self, spot: Spot) -> bool:
        eff_bb = spot.hero_stack / spot.big_blind if spot.big_blind else 1e9
        return (self._active_blueprint(eff_bb) is not None
                and not spot.board                  # preflop
                and spot.num_opponents == 1         # heads-up
                and eff_bb <= self.pushfold_max_bb   # short enough to jam/fold
                and len(spot.hero) == 2)

    def _pushfold_decision(self, spot: Spot) -> Decision | None:
        if not self._is_pushfold_spot(spot):
            return None
        eff_bb = spot.hero_stack / spot.big_blind
        bp = self._active_blueprint(eff_bb)
        facing_jam = spot.to_call > spot.big_blind   # opponent has shoved into us
        role = "BB" if facing_jam else "SB"
        probs = bp.action_probs(role, spot.hero)
        if not probs:
            return None
        act = max(probs, key=probs.get)
        note = (f"GTO push/fold blueprint ({bp.stack:g}bb, ~{eff_bb:.0f}bb "
                f"eff) as {role}: {probs}")
        if role == "SB":
            if act == "j":
                return Decision(ALL_IN, spot.hero_stack, rationale=f"jam — {note}")
            return Decision(FOLD, 0.0, rationale=f"fold — {note}")
        # BB facing a jam
        if act == "c":
            return Decision(CALL, min(spot.to_call, spot.hero_stack),
                            rationale=f"call all-in — {note}")
        return Decision(FOLD, 0.0, rationale=f"fold — {note}")
