"""Name the card crops the bot harvested (collector.py) and fold them into the
template set.

    python label_templates.py

Crops are grouped by the bot's guess. For each group it shows a montage; you
confirm with one keystroke:
    [Enter] the guess is correct -> label the whole group
    Kd      the guess was wrong  -> label the whole group as Kd (use T for ten)
    m       label this group one crop at a time
    s       skip this group (leave it pending for next time)
    d       delete this group (junk crops)
    q       quit (unhandled groups stay pending)

Confirmed crops become rank+suit templates in config/card_templates/{ranks,suits}/
and are removed from pending/. Collect many, then run dedup_templates.py to merge
near-identical ones so matching stays fast.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

from pokerbot import vision
from pokerbot.collector import PENDING_DIR

RANKS = "23456789TJQKA"
SUITS = "shdc"
CAP = 40   # max samples kept per class here; dedup_templates.py trims later


def _guess_of(path: Path) -> str:
    parts = path.stem.split("__")          # source__guess__conf__stamp
    return parts[1] if len(parts) > 1 else "NEW"


def _save_glyph(directory: Path, cls: str, zone_bin) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    existing = sorted(directory.glob(f"{cls}_*.png"))
    if len(existing) >= CAP:
        return
    idx = 1 + max([int(p.stem.split("_")[1]) for p in existing], default=-1)
    cv2.imwrite(str(directory / f"{cls}_{idx}.png"), zone_bin)


def _ingest(path: Path, card: str) -> bool:
    card = card.strip()
    if len(card) != 2 or card[0].upper() not in RANKS or card[1].lower() not in SUITS:
        print(f"    ! '{card}' invalid - left pending")
        return False
    crop = cv2.imread(str(path))
    if crop is None:
        return False
    rz, sz = vision.split_rank_suit(crop)
    _save_glyph(vision.RANK_DIR, card[0].upper(), vision._binarize_glyph(rz))
    _save_glyph(vision.SUIT_DIR, card[1].lower(), vision._binarize_glyph(sz))
    return True


def _montage(paths, cols=6, cell=96):
    paths = paths[:24]
    rows = (len(paths) + cols - 1) // cols
    canvas = np.full((rows * cell, cols * cell, 3), 30, np.uint8)
    for i, p in enumerate(paths):
        img = cv2.imread(str(p))
        if img is None:
            continue
        g = cv2.resize(img, (cell - 8, cell - 8))
        r, c = divmod(i, cols)
        canvas[r * cell + 4:r * cell + 4 + g.shape[0],
               c * cell + 4:c * cell + 4 + g.shape[1]] = g
    return canvas


def _show(win, img):
    cv2.imshow(win, img)
    cv2.waitKey(60)   # let the window render before we block on input()


def main():
    files = sorted(PENDING_DIR.glob("*.png")) if PENDING_DIR.exists() else []
    if not files:
        print("no pending crops. Run watch.py --collect (or play.py --collect) first.")
        return

    groups = defaultdict(list)
    for f in files:
        groups[_guess_of(f)].append(f)
    print(f"{len(files)} pending crops in {len(groups)} guess-groups.\n")

    win = "label (see montage)"
    # real-card guesses first (easy confirms), NEW last
    order = sorted(groups, key=lambda g: (g == "NEW", -len(groups[g])))
    quit_ = False
    for guess in order:
        if quit_:
            break
        paths = groups[guess]
        _show(win, _montage(paths))
        ans = input(f"[{len(paths)}] guessed '{guess}'  "
                    f"(Enter=confirm / card / m / s / d / q): ").strip()

        if ans == "q":
            break
        if ans == "s":
            continue
        if ans == "d":
            for p in paths:
                p.unlink(missing_ok=True)
            print(f"    deleted {len(paths)}")
            continue
        if ans == "m":                       # per-crop
            for p in paths:
                _show(win, cv2.resize(cv2.imread(str(p)), (240, 240)))
                a = input(f"    {p.name}  (card / s=skip / d=del / q): ").strip()
                if a == "q":
                    quit_ = True
                    break
                if a == "s":
                    continue
                if a == "d":
                    p.unlink(missing_ok=True)
                    continue
                if _ingest(p, a):
                    p.unlink(missing_ok=True)
            continue

        card = guess if ans == "" else ans
        if card == "NEW":
            print("    (type the card - there's no guess to confirm)")
            continue
        done = sum(1 for p in paths if _ingest(p, card) and (p.unlink(missing_ok=True) or True))
        print(f"    labeled {done} as {card}")

    cv2.destroyAllWindows()
    left = len(list(PENDING_DIR.glob("*.png")))
    print(f"\ndone. {left} crops still pending. "
          f"Ranks/suits now: {sorted(vision._load_glyph_templates(vision.RANK_DIR))} / "
          f"{sorted(vision._load_glyph_templates(vision.SUIT_DIR))}")


if __name__ == "__main__":
    main()
