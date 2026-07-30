"""Harvest card crops the reader is unsure about, for later labeling.

While the bot runs (watch.py --collect or play.py --collect), every hole/board
card region is offered to the collector. It saves the raw crop to
config/card_templates/pending/ when the read is LOW-CONFIDENCE or UNRECOGNIZED
(i.e. a new rendering or a card we can't yet confirm) - not when it's already
sure. It de-dupes so a card sitting on the board for a whole hand is saved once,
not every frame. Let the game run AFK and it piles up diverse samples; then run
label_templates.py to name them and fold them into the template set.

The point: more (labeled) samples => more references to match against => more
robust recognition. dedup_templates.py later merges near-identical ones so the
extra samples don't slow matching down.
"""
from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from . import vision

PENDING_DIR = vision.TEMPLATE_DIR / "pending"


class TemplateCollector:
    def __init__(self, conf_max: float = 0.6, max_pending: int = 1200):
        # collect only cards read below this confidence (or not read at all)
        self.conf_max = conf_max
        self.max_pending = max_pending
        self.dir = PENDING_DIR
        self.dir.mkdir(parents=True, exist_ok=True)
        self._last: dict[str, np.ndarray | None] = {}   # source -> last saved signature
        self._count = len(list(self.dir.glob("*.png")))
        self.saved = 0

    def consider(self, crop, source: str, guess: str | None, conf: float,
                 tilted: bool = False) -> None:
        """Offer one card region. `guess`/`conf` are what read_card already
        returned for it, so we don't re-run recognition."""
        if crop is None or crop.size == 0 or self._count >= self.max_pending:
            return
        # nothing there (empty seat / no board card yet)
        if guess is None and not vision._is_card_present(crop):
            return
        sig = self._sig(crop)
        # already confident about this card -> remember it, don't collect
        if guess is not None and conf >= self.conf_max:
            self._last[source] = sig
            return
        # same card still sitting in this slot -> skip (de-dupe within a hand)
        if self._similar(sig, self._last.get(source)):
            return
        self._last[source] = sig
        self._save(crop, source, guess, conf)

    def _sig(self, crop):
        rz, sz = vision.split_rank_suit(crop)
        return (vision._norm_glyph(vision._binarize_glyph(rz)),
                vision._norm_glyph(vision._binarize_glyph(sz)))

    @staticmethod
    def _similar(a, b) -> bool:
        if a is None or b is None:
            return False
        ar, as_ = a
        br, bs = b
        if ar is None or br is None:
            return False
        rs = float(cv2.matchTemplate(ar, br, cv2.TM_CCOEFF_NORMED).max())
        ss = 1.0
        if as_ is not None and bs is not None:
            ss = float(cv2.matchTemplate(as_, bs, cv2.TM_CCOEFF_NORMED).max())
        return rs > 0.9 and ss > 0.9

    def _save(self, crop, source: str, guess: str | None, conf: float) -> None:
        g = guess or "NEW"
        stamp = int(time.time() * 1000) % 100000
        fn = f"{source}__{g}__{conf:.2f}__{stamp:05d}.png"
        cv2.imwrite(str(self.dir / fn), crop)
        self._count += 1
        self.saved += 1
