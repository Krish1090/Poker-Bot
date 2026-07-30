"""Capture rank/suit card templates from this poker client.

Card recognition matches the RANK glyph and SUIT glyph by shape (essential for a
2-colour deck, where colour can't tell spade from club). Run this over a few
hands, telling it which cards are on screen; it slices each card region into its
rank and suit zones and saves them to config/card_templates/{ranks,suits}/.
A handful of hands covers all 13 ranks + 4 suits -> all 52 cards.

    python grab_templates.py --board "Qs 6c 6h"          # grab live, label the board
    python grab_templates.py --hole "7d Ks" --board "Qs 6c 6h Td Ac"
    python grab_templates.py --image config/calib/calib_frame.png --board "Qs 6c 6h"
    python grab_templates.py                              # interactive prompts

Use T for ten (e.g. Td). Coverage is printed each run so you know what's missing.
Note: hole-card capture needs each hole region boxed around ONE card; if your
hero_cards boxes still cover both cards, re-box them first (calibrate.py
--only hero_cards) or just capture from the board (it cycles all ranks/suits).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2

from pokerbot.adb import AdbDevice
from pokerbot.regions import TableLayout, DEFAULT_PATH
from pokerbot.capture import crop_ratio
from pokerbot import vision

RANKS = "23456789TJQKA"
SUITS = "shdc"
MAX_SAMPLES = 5   # keep up to this many samples per rank/suit


def _save_glyph(directory: Path, cls: str, zone_bin) -> bool:
    directory.mkdir(parents=True, exist_ok=True)
    existing = sorted(directory.glob(f"{cls}_*.png"))
    if len(existing) >= MAX_SAMPLES:
        return False
    idx = 1 + max([int(p.stem.split("_")[1]) for p in existing], default=-1)
    cv2.imwrite(str(directory / f"{cls}_{idx}.png"), zone_bin)
    return True


def _ingest(crop, card: str) -> str:
    card = card.strip()
    if len(card) != 2:
        return f"  ! '{card}' must be 2 chars (e.g. Ah, Td) - skipped"
    rank, suit = card[0].upper(), card[1].lower()
    if rank not in RANKS or suit not in SUITS:
        return f"  ! '{card}' invalid rank/suit - skipped"
    if not vision._is_card_present(crop):
        return f"  ! {card}: no card detected in that region - skipped"
    rz, sz = vision.split_rank_suit(crop)
    r = _save_glyph(vision.RANK_DIR, rank, vision._binarize_glyph(rz))
    s = _save_glyph(vision.SUIT_DIR, suit, vision._binarize_glyph(sz))
    return f"  {card}: rank[{'saved' if r else 'full'}] suit[{'saved' if s else 'full'}]"


def _coverage() -> None:
    rt = vision._load_glyph_templates(vision.RANK_DIR)
    st = vision._load_glyph_templates(vision.SUIT_DIR)
    miss_r = [r for r in RANKS if r not in rt]
    miss_s = [s for s in SUITS if s not in st]
    print(f"ranks: {13 - len(miss_r)}/13" +
          (f"   still missing: {' '.join(miss_r)}" if miss_r else "   COMPLETE"))
    print(f"suits: {4 - len(miss_s)}/4" +
          (f"   still missing: {' '.join(miss_s)}" if miss_s else "   COMPLETE"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serial", default=None, help="adb serial")
    ap.add_argument("--image", default=None, help="use a saved frame instead of a live grab")
    ap.add_argument("--hole", default=None, help='hole cards, e.g. "7d Ks"')
    ap.add_argument("--board", default=None, help='board cards, e.g. "Qs 6c 6h"')
    args = ap.parse_args()

    if args.image:
        frame = cv2.imread(args.image)
        if frame is None:
            raise SystemExit(f"cannot read {args.image}")
    else:
        dev = AdbDevice(serial=args.serial)
        if not dev.connect():
            raise SystemExit("ADB connect failed. Enable ADB in BlueStacks settings.")
        frame = dev.grab()

    lay = TableLayout.load(DEFAULT_PATH)

    hole, board = args.hole, args.board
    if hole is None and board is None:
        print(f"{len(lay.hero_cards)} hole regions, {len(lay.board_cards)} board regions")
        hole = input("hole cards (space-sep, blank=skip): ").strip()
        board = input("board cards (space-sep, blank=skip): ").strip()

    for label, regions, cards in [("hole", lay.hero_cards, hole),
                                  ("board", lay.board_cards, board)]:
        if not cards:
            continue
        for i, card in enumerate(cards.split()):
            if i >= len(regions):
                print(f"  ! more {label} cards than regions ({len(regions)}) - stopping")
                break
            print(_ingest(crop_ratio(frame, regions[i]), card))

    print()
    _coverage()


if __name__ == "__main__":
    main()
