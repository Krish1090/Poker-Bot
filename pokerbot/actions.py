"""Execute a Decision on the table via ADB taps.

Maps engine actions to taps on the calibrated FOLD / CALL / RAISE buttons.
Defaults to DRY-RUN (describe the tap without sending it) — acting on a live
game must be opted into explicitly.

Bet/raise SIZING is app-specific: most clients open a slider or preset chips
after you tap RAISE. We tap the raise button and flag sizing as the one piece
that needs per-client wiring (see set_raise_amount TODO). Fold/check/call are
single, reliable taps.
"""
from __future__ import annotations

import logging
import random
import time

from engine.types import FOLD, CHECK, CALL, RAISE, ALL_IN
from .adb import AdbDevice
from .regions import TableLayout

logger = logging.getLogger(__name__)


class Actor:
    def __init__(self, device: AdbDevice, layout: TableLayout, dry_run: bool = True):
        self.device = device
        self.layout = layout
        self.dry_run = dry_run

    def _tap(self, region, what: str) -> str:
        if region is None:
            return f"[no '{what}' button calibrated — skipped]"
        if self.dry_run:
            return f"[dry-run] would tap {what}"
        # small human-ish jitter so taps aren't robotically identical in timing
        time.sleep(random.uniform(0.15, 0.45))
        self.device.tap_region(region)
        return f"tapped {what}"

    def execute(self, decision) -> str:
        a = decision.action
        if a == FOLD:
            return self._tap(self.layout.btn_fold, "FOLD")
        if a in (CHECK, CALL):
            # check and call share the same button in virtually every client
            return self._tap(self.layout.btn_call, "CHECK/CALL")
        if a in (RAISE, ALL_IN):
            # TODO(per-client): after this tap, set the bet size via slider/presets
            # to decision.amount. For now we commit the raise button only.
            return self._tap(self.layout.btn_raise, f"RAISE/BET (~{decision.amount:g})")
        return f"[unknown action {a!r} — no tap]"
