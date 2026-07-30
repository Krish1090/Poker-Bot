"""Merge near-identical card templates so matching stays fast.

More samples per rank/suit make recognition more robust, but each extra sample is
another correlation at match time. This keeps a diverse few per class and deletes
the near-duplicates (and enforces a hard cap per class).

    python dedup_templates.py                    # dry run - show what it would trim
    python dedup_templates.py --apply            # actually delete the duplicates
    python dedup_templates.py --apply --sim 0.93 --max 8
"""
from __future__ import annotations

import argparse

import cv2

from pokerbot import vision


def _dedup_dir(directory, sim: float, cap: int, apply: bool) -> tuple[int, int]:
    by_cls: dict[str, list] = {}
    for p in sorted(directory.glob("*.png")):
        n = vision._norm_glyph(cv2.imread(str(p), cv2.IMREAD_GRAYSCALE))
        if n is not None:
            by_cls.setdefault(p.stem.split("_")[0], []).append((p, n))

    kept_total = removed_total = 0
    for cls, items in sorted(by_cls.items()):
        kept = []
        for p, n in items:
            dup = any(float(cv2.matchTemplate(n, k, cv2.TM_CCOEFF_NORMED).max()) > sim
                      for _, k in kept)
            if dup or len(kept) >= cap:
                removed_total += 1
                if apply:
                    p.unlink(missing_ok=True)
            else:
                kept.append((p, n))
        kept_total += len(kept)
        flag = "" if len(kept) == len(items) else "  <-"
        print(f"  {cls}: {len(items):3d} -> {len(kept):2d}{flag}")
    return kept_total, removed_total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="delete duplicates (default: dry run)")
    ap.add_argument("--sim", type=float, default=0.93,
                    help="similarity above which two samples are duplicates (0-1)")
    ap.add_argument("--max", type=int, default=8, help="max samples kept per class")
    args = ap.parse_args()

    for name, directory in [("ranks", vision.RANK_DIR), ("suits", vision.SUIT_DIR)]:
        if not directory.exists():
            continue
        print(f"{name}:")
        kept, removed = _dedup_dir(directory, args.sim, args.max, args.apply)
        verb = "removed" if args.apply else "would remove"
        print(f"  => keep {kept}, {verb} {removed}\n")
    if not args.apply:
        print("dry run - re-run with --apply to delete.")


if __name__ == "__main__":
    main()
