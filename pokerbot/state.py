"""Assemble a structured GameState from a captured frame + calibrated layout."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import cv2
import numpy as np

from .capture import crop_ratio
from .regions import TableLayout
from . import vision


@dataclass
class SeatState:
    index: int
    stack: float | None = None
    bet: float | None = None
    active: bool = True       # still in the hand (has cards)?


@dataclass
class GameState:
    hero_cards: list[str] = field(default_factory=list)
    board: list[str] = field(default_factory=list)
    pot: float | None = None
    seats: list[SeatState] = field(default_factory=list)
    dealer_seat: int | None = None   # seat index holding the dealer button
    our_turn: bool = False
    confidence: float = 1.0          # min card confidence seen; low => don't trust

    @property
    def street(self) -> str:
        return {0: "preflop", 3: "flop", 4: "turn", 5: "river"}.get(len(self.board), "?")

    def active_opponents(self, hero_seat: int = 0) -> int:
        return sum(1 for i, s in enumerate(self.seats)
                   if i != hero_seat and s.active and (s.stack or 0) > 0)

    def pretty(self) -> str:
        hero = " ".join(self.hero_cards) or "??"
        board = " ".join(self.board) or "-"
        seats = ", ".join(
            f"S{s.index}{'*' if s.index == self.dealer_seat else ''}:"
            f"{_fmt(s.stack)}/{_fmt(s.bet)}{'' if s.active else '(out)'}"
            for s in self.seats
        )
        turn = "YOUR TURN" if self.our_turn else "wait"
        btn = "?" if self.dealer_seat is None else f"S{self.dealer_seat}"
        return (f"[{turn}] {self.street} hole={hero} board={board} "
                f"pot={_fmt(self.pot)} btn={btn} conf={self.confidence:.2f}\n"
                f"  seats(stack/bet): {seats}")


def _fmt(v):
    return "?" if v is None else f"{v:g}"


class StateReader:
    def __init__(self, layout: TableLayout, smooth_window: int = 4):
        self.layout = layout
        # per-slot recent reads, for temporal smoothing (a card doesn't change
        # within a hand, so a noisy single-frame misread is outvoted)
        self.smooth_window = smooth_window
        self._hist: dict[str, deque] = {}

    def _smooth(self, slot: str, card: str | None, conf: float):
        """Confidence-weighted vote over the last few frames for one card slot.
        Kills frame-to-frame flip-flopping; a genuinely new card wins within a
        few frames once it's read consistently."""
        if self.smooth_window <= 1:
            return card, conf
        h = self._hist.setdefault(slot, deque(maxlen=self.smooth_window))
        h.append((card, conf))
        tally: dict[str, float] = {}
        for c, cf in h:
            if c is not None:
                tally[c] = tally.get(c, 0.0) + max(cf, 0.05)
        if not tally:
            return None, 0.0
        best = max(tally, key=tally.get)
        recent = [cf for c, cf in h if c == best]
        return best, (recent[-1] if recent else conf)

    def read(self, frame: np.ndarray, collector=None) -> GameState:
        gs = GameState()
        conf = 1.0

        for i, region in enumerate(self.layout.hero_cards):
            crop = crop_ratio(frame, region)
            card, c = vision.read_card(crop, tilted=True)
            if collector is not None:
                collector.consider(crop, f"hole{i}", card, c, tilted=True)
            card, c = self._smooth(f"hole{i}", card, c)
            if card:
                gs.hero_cards.append(card)
                conf = min(conf, c)

        for i, region in enumerate(self.layout.board_cards):
            crop = crop_ratio(frame, region)
            card, c = vision.read_card(crop)
            if collector is not None:
                collector.consider(crop, f"board{i}", card, c)
            card, c = self._smooth(f"board{i}", card, c)
            if card:
                gs.board.append(card)
                conf = min(conf, c)

        if self.layout.pot:
            gs.pot = vision.read_number(crop_ratio(frame, self.layout.pot))

        # Per-seat lists are indexed by seat (index 0 = hero, then clockwise). A
        # None slot means "not applicable / uncalibrated" (e.g. hero has no
        # card-backs) and is skipped, so opponents stay aligned to their seat.
        def _at(lst, i):
            return lst[i] if (i < len(lst) and lst[i] is not None) else None

        n = max(len(self.layout.seat_stacks), len(self.layout.seat_bets),
                len(self.layout.seat_active))
        for i in range(n):
            seat = SeatState(index=i)
            if _at(self.layout.seat_stacks, i) is not None:
                seat.stack = vision.read_number(crop_ratio(frame, self.layout.seat_stacks[i]))
            if _at(self.layout.seat_bets, i) is not None:
                seat.bet = vision.read_number(crop_ratio(frame, self.layout.seat_bets[i]))
            if _at(self.layout.seat_active, i) is not None:
                seat.active = _region_occupied(crop_ratio(frame, self.layout.seat_active[i]))
            # else seat.active stays default True (hero, or uncalibrated seat).
            gs.seats.append(seat)

        gs.dealer_seat = _detect_dealer(frame, self.layout.dealer_markers)

        # "Is it our turn?" The bet-sizing slider only renders on our turn, so its
        # presence is the most reliable signal; fall back to a turn-indicator
        # highlight only if the slider wasn't calibrated.
        if self.layout.bet_slider:
            gs.our_turn = _slider_active(crop_ratio(frame, self.layout.bet_slider))
        elif self.layout.turn_indicator:
            gs.our_turn = _indicator_active(crop_ratio(frame, self.layout.turn_indicator))

        gs.confidence = conf if (gs.hero_cards or gs.board) else 0.0
        return gs


# The sizing-slider panel has a distinctive warm tan/gold background. When it's
# NOT our turn, that same screen rectangle shows the blue card-backs / felt, so
# the fraction of gold pixels separates the two states cleanly (measured ~53% on
# our turn vs ~3% waiting). Tune against real on-turn / off-turn crops if the
# slider is themed differently in another room.
SLIDER_GOLD_MIN = 0.20  # >this fraction of gold-panel pixels => slider showing


def slider_score(img: np.ndarray) -> float:
    """Fraction of warm tan/gold panel pixels (0..1). High => the slider is up."""
    if img.size == 0:
        return 0.0
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    gold = (h >= 10) & (h <= 35) & (s > 40) & (v > 70)
    return float(gold.mean())


def _slider_active(img: np.ndarray) -> bool:
    return slider_score(img) > SLIDER_GOLD_MIN


def _indicator_active(img: np.ndarray) -> bool:
    """The turn indicator region brightens / lights up on our turn."""
    if img.size == 0:
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float(gray.mean()) > 90


def _region_occupied(img: np.ndarray, thresh: float = 0.15) -> bool:
    """Heuristic 'something is here' (card-backs at a seat): enough bright pixels."""
    if img.size == 0:
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float((gray > 120).mean()) > thresh


def _detect_dealer(frame: np.ndarray, markers) -> int | None:
    """The dealer button is a bright disc; pick the seat whose marker region is
    brightest, if clearly above the others."""
    if not markers:
        return None
    scores = []
    for region in markers:
        img = crop_ratio(frame, region)
        if img.size == 0:
            scores.append(0.0)
            continue
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        scores.append(float(gray.mean()))
    best = int(np.argmax(scores))
    # require the button-seat to stand out, else we're unsure
    others = sorted(scores, reverse=True)
    if len(others) > 1 and others[0] - others[1] < 12:
        return None
    return best
