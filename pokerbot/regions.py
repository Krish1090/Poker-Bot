"""Named table regions, stored as proportional ratios of the game frame.

Each region is {"x1","y1","x2","y2"} with values in 0-1, so the layout is
independent of window size / DPI / resolution (same idea as dls_bot). The
calibration tool writes config/regions.json; capture.crop_ratio() turns a
region back into pixels against whatever frame size we capture.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

Region = dict  # {"x1": float, "y1": float, "x2": float, "y2": float}


def region_from_box(box, shape) -> Region:
    """box=(x1,y1,x2,y2) in pixels, shape=(h,w,...) -> ratio region."""
    h, w = shape[:2]
    x1, y1, x2, y2 = box
    return {"x1": round(x1 / w, 4), "y1": round(y1 / h, 4),
            "x2": round(x2 / w, 4), "y2": round(y2 / h, 4)}


def region_center_ratio(region: Region) -> tuple[float, float]:
    return ((region["x1"] + region["x2"]) / 2, (region["y1"] + region["y2"]) / 2)


@dataclass
class TableLayout:
    window_title: str = "BlueStacks"
    hero_cards: list[Region] = field(default_factory=list)   # 2 cards
    board_cards: list[Region] = field(default_factory=list)  # up to 5 cards
    pot: Region | None = None
    seat_stacks: list[Region] = field(default_factory=list)
    seat_bets: list[Region] = field(default_factory=list)
    # per-seat dealer-button location: whichever has the button is the dealer
    dealer_markers: list[Region] = field(default_factory=list)
    # per-seat "is this seat still in the hand?" (e.g. card-backs present)
    seat_active: list[Region] = field(default_factory=list)
    btn_fold: Region | None = None
    btn_call: Region | None = None
    btn_raise: Region | None = None
    # the bet/raise sizing slider panel (presets + / - + track). It only appears
    # on your turn, so its presence is the primary "is it our turn?" signal.
    bet_slider: Region | None = None
    turn_indicator: Region | None = None  # optional fallback our-turn signal

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(self.__dict__, indent=2))

    @classmethod
    def load(cls, path: str | Path) -> "TableLayout":
        return cls(**json.loads(Path(path).read_text()))


DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "regions.json"
