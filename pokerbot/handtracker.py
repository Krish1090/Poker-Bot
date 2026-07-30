"""Infer opponents' actions from frame-to-frame GameState changes.

The bot only sees snapshots, so we reconstruct what each opponent DID by diffing
consecutive states: a seat whose bet jumped above the going price raised; one
that merely matched it called; one that went inactive while owing chips folded.
On the preflop->flop transition we classify each opponent's preflop line (fold /
limp / raise) from what they committed. These feed the OpponentModel.

This is best-effort: at ~1-2 fps fast actions can be missed, and it needs live
tuning. The action-classification logic itself is unit-tested on synthetic
sequences (tests/test_handtracker.py). Seat-name reading (to key models per
player) is a TODO; until then seats are keyed by index.
"""
from __future__ import annotations

from .opponents import TableModel

EPS = 1e-6


class HandTracker:
    def __init__(self, table: TableModel, hero_seat: int = 0, big_blind: float = 1.0,
                 seat_names: dict | None = None):
        self.table = table
        self.hero_seat = hero_seat
        self.bb = big_blind
        self.seat_names = seat_names or {}   # seat index -> player name
        self._reset_hand()
        self.sig = None

    def name_for(self, seat: int) -> str:
        return self.seat_names.get(seat, f"seat{seat}")

    def _reset_hand(self):
        self.prev_bet: dict[int, float] = {}
        self.prev_active: dict[int, bool] = {}
        self.street = "preflop"
        self.street_max = self.bb          # current price to match this street
        self.pf_committed: dict[int, float] = {}
        self.pf_classified = False

    # -- main entry --------------------------------------------------------
    def update(self, gs):
        sig = tuple(gs.hero_cards)
        if sig and sig != self.sig:        # a new hand has been dealt
            self._start_hand(gs)
            self.sig = sig

        street = gs.street
        if street != self.street:
            if self.street == "preflop" and not self.pf_classified:
                self._classify_preflop(gs)
            self.street = street
            self.street_max = 0.0          # bets reset each new street

        self._infer_actions(gs)
        self._snapshot(gs)

    # -- hand lifecycle ----------------------------------------------------
    def _start_hand(self, gs):
        self._reset_hand()
        for i, s in enumerate(gs.seats):
            if i != self.hero_seat and s.active:
                self.table.get(self.name_for(i)).note_hand()
        self._snapshot(gs)

    def _classify_preflop(self, gs):
        """At the flop, label each opponent's preflop action from commitment."""
        for i, s in enumerate(gs.seats):
            if i == self.hero_seat:
                continue
            committed = self.pf_committed.get(i, 0.0)
            if not s.active and committed <= self.bb + EPS:
                continue                          # folded preflop, nothing voluntary
            raised = committed > self.bb + EPS
            limped = abs(committed - self.bb) <= EPS
            self.table.get(self.name_for(i)).note_preflop(
                voluntary=committed > 0, raised=raised, limped=limped)
        self.pf_classified = True

    # -- per-frame action inference ---------------------------------------
    def _infer_actions(self, gs):
        for i, s in enumerate(gs.seats):
            if i == self.hero_seat:
                continue
            cur_bet = s.bet or 0.0
            prev_bet = self.prev_bet.get(i, 0.0)
            was_active = self.prev_active.get(i, True)
            model = self.table.get(self.name_for(i))

            if self.street == "preflop":
                self.pf_committed[i] = max(self.pf_committed.get(i, 0.0), cur_bet)

            # fold: went inactive while owing chips to a live bet
            if was_active and not s.active:
                if self.street_max > prev_bet + EPS:
                    model.note_faced_bet(folded=True)
                continue

            if cur_bet > prev_bet + EPS:
                if cur_bet > self.street_max + EPS:          # raised the price
                    self.street_max = cur_bet
                    if self.street != "preflop":
                        model.note_postflop(aggressive=True)
                else:                                        # matched -> called a bet
                    if self.street != "preflop":
                        model.note_postflop(aggressive=False)
                        model.note_faced_bet(folded=False)

    def _snapshot(self, gs):
        for i, s in enumerate(gs.seats):
            self.prev_bet[i] = s.bet or 0.0
            self.prev_active[i] = s.active
