"""Turn cropped image regions into structured values: numbers and cards.

Two jobs:
  read_number()  -- OCR a money/chip value (pot, stack, bet)
  read_card()    -- recognize a playing card (rank + suit)

Card recognition uses template matching against per-rank/suit images you
capture once from your client (see tools/grab_card_templates.py). Until those
templates exist, read_card falls back to OCR for the rank and a color heuristic
for the suit, and flags low confidence so the bot can fold/skip rather than act
on garbage.
"""
from __future__ import annotations

import re
from pathlib import Path

import cv2
import numpy as np

try:
    import pytesseract
    from . import config as _cfg  # configures the tesseract binary path on import
    _cfg.configure_tesseract()
except Exception:  # pragma: no cover
    pytesseract = None

RANKS = "23456789TJQKA"
SUITS = "shdc"  # spades, hearts, diamonds, clubs

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "config" / "card_templates"


# ---------------------------------------------------------------- numbers ----
def _prep_for_ocr(img: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # poker text is usually light-on-dark; invert if background is light
    if th.mean() > 127:
        th = cv2.bitwise_not(th)
    return th


def _likely_has_text(img: np.ndarray) -> bool:
    """Cheap gate before the (slow) OCR call: a region with a number has real
    contrast; empty felt / a blank bet spot is nearly uniform. Skips those so we
    don't pay ~150 ms of Tesseract per empty region."""
    if img.size == 0:
        return False
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float(gray.std()) > 22.0


def read_number(img: np.ndarray) -> float | None:
    """OCR a monetary/chip value. Returns float or None if unreadable/empty."""
    if pytesseract is None or img.size == 0 or not _likely_has_text(img):
        return None
    th = _prep_for_ocr(img)
    cfg = "--psm 7 -c tessedit_char_whitelist=0123456789.,KMkm$"
    text = pytesseract.image_to_string(th, config=cfg).strip()
    return _parse_money(text)


def _parse_money(text: str) -> float | None:
    text = text.replace("$", "").strip().lower()
    suffix = "k" if "k" in text else ("m" if "m" in text else "")
    text = text.replace(",", "")
    # Chip counts are integers; without a k/m suffix a '.' is a thousands
    # separator (OCR reads "1,728" as "1.728"), not a decimal point -> strip it.
    if not suffix:
        text = text.replace(".", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*([km]?)", text)
    if not m:
        return None
    val = float(m.group(1))
    if m.group(2) == "k":
        val *= 1_000
    elif m.group(2) == "m":
        val *= 1_000_000
    return val


# ------------------------------------------------------------------ cards ----
# Recognition decomposes a card into its RANK glyph (top) and SUIT glyph (bottom)
# and matches each by SHAPE against templates captured from this client (see
# grab_templates.py). Shape matching is essential for a 2-color deck, where
# colour alone can't tell spade from club or heart from diamond -- colour only
# narrows red-vs-black, then the symbol's shape decides. 13 rank + 4 suit
# templates (a few samples each) cover all 52 cards.
RANK_DIR = TEMPLATE_DIR / "ranks"
SUIT_DIR = TEMPLATE_DIR / "suits"
CARD_RANK_FRAC = 0.56   # top this fraction of a card crop = rank, rest = suit


def _binarize_glyph(crop: np.ndarray) -> np.ndarray:
    """White-card background -> 0, the rank/suit glyph -> 255. Black glyphs come
    from 'dark', red glyphs from the red mask; green felt and blue card-art are
    excluded so stray background doesn't pollute the shape."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    red = ((h < 10) | (h > 170)) & (s > 80) & (v > 60)
    green = (h >= 35) & (h <= 85) & (s > 40)
    blue = (h >= 90) & (h <= 140) & (s > 40)
    fg = ((gray < 150) & ~green & ~blue) | red
    return _clean_mask(fg.astype(np.uint8) * 255)


def _clean_mask(mask: np.ndarray) -> np.ndarray:
    """Remove tiny isolated speckles only (a few stray pixels of noise), keeping
    the glyph and all its real parts. Deliberately conservative: aggressive
    component filtering also strips thin legit parts (a spade's stem, the '1' of
    a '10'), which corrupts the shape/solidity and misreads suits - so we don't."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    if n <= 2:
        return mask
    out = np.zeros_like(mask)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= 10:      # drop <10px speckle dots only
            out[labels == i] = 255
    return out


def split_rank_suit(crop: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    cut = max(1, int(crop.shape[0] * CARD_RANK_FRAC))
    return crop[:cut], crop[cut:]


def is_red_suit(suit_crop: np.ndarray) -> bool:
    hsv = cv2.cvtColor(suit_crop, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    red = ((h < 10) | (h > 170)) & (s > 80) & (v > 60)
    return float(red.mean()) > 0.02


GLYPH_SIZE = 48   # normalized glyph canvas (square)


def _norm_glyph(binimg: np.ndarray) -> np.ndarray | None:
    """Crop a binarized glyph to its bounding box and centre it on a fixed square
    canvas (aspect preserved). This removes position and scale differences, so a
    corner-placed hero glyph and a centred board glyph compare on shape alone."""
    ys, xs = np.where(binimg > 0)
    if len(xs) < 8:
        return None
    crop = binimg[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = crop.shape
    scale = (GLYPH_SIZE - 6) / max(h, w)
    nh, nw = max(1, int(h * scale)), max(1, int(w * scale))
    small = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((GLYPH_SIZE, GLYPH_SIZE), np.uint8)
    y0, x0 = (GLYPH_SIZE - nh) // 2, (GLYPH_SIZE - nw) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = small
    return canvas


def _load_glyph_templates(directory) -> dict[str, list[np.ndarray]]:
    out: dict[str, list[np.ndarray]] = {}
    if not directory.exists():
        return out
    for p in sorted(directory.glob("*.png")):
        cls = p.stem.split("_")[0]            # "Q_2" -> "Q",  "s_0" -> "s"
        img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        norm = _norm_glyph(_clean_mask(img)) if img is not None else None
        if norm is not None:
            out.setdefault(cls, []).append(norm)
    return out


def _solidity(binimg: np.ndarray) -> float | None:
    """Filled-area / convex-hull-area of the largest blob. A club's lobed gaps
    make it less solid (~0.79) than a spade (~0.87); a diamond is near-convex."""
    cnts, _ = cv2.findContours(binimg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    c = max(cnts, key=cv2.contourArea)
    hull = cv2.contourArea(cv2.convexHull(c))
    return cv2.contourArea(c) / hull if hull > 0 else None


def _class_solidities(templates: dict[str, list[np.ndarray]]) -> dict[str, float]:
    out = {}
    for cls, imgs in templates.items():
        vals = [s for s in (_solidity(im) for im in imgs) if s is not None]
        if vals:
            out[cls] = sum(vals) / len(vals)
    return out


_RANK_T = _load_glyph_templates(RANK_DIR)
_SUIT_T = _load_glyph_templates(SUIT_DIR)
_SUIT_SOL = _class_solidities(_SUIT_T)

# below this template-score gap, spade vs club is treated as a tie and decided
# by solidity instead (they're the shape-similar black pair).
_SC_TIE = 0.12


def _best_glyph(zone_bin: np.ndarray, templates, tilted: bool = False):
    scores = _class_scores(zone_bin, templates, tilted)
    if not scores:
        return None, -1.0
    best = max(scores, key=scores.get)
    return best, scores[best]


# Hole cards are shown as a tilted peel, so the query is searched over a range of
# rotations against the (upright) templates. +/-40 deg covers the peel tilt while
# staying well clear of 180 deg (which would let 6 and 9 collide).
_ROT_ANGLES = (-40, -30, -20, -10, 10, 20, 30, 40)


def _rotate(img: np.ndarray, a: float) -> np.ndarray:
    h, w = img.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1.0)
    return cv2.warpAffine(img, M, (w, h))


def _class_scores(zone_bin: np.ndarray, templates, tilted: bool = False):
    """Best correlation to each class. Query and templates are both bbox-
    normalized to the same canvas, so this compares shape independent of where
    the glyph sat in the crop or how big it was. `tilted` (hole cards) also tries
    the query at several rotations so a tilted card matches an upright template;
    board cards are upright so they skip that and stay fast."""
    q = _norm_glyph(zone_bin)
    if q is None:
        return {}
    variants = [q] + [_rotate(q, a) for a in _ROT_ANGLES] if tilted else [q]
    out = {}
    for cls, imgs in templates.items():
        out[cls] = max((float(cv2.matchTemplate(qv, t, cv2.TM_CCOEFF_NORMED).max())
                        for qv in variants for t in imgs), default=-1.0)
    return out


def _classify_suit(suit_bin: np.ndarray, red: bool, tilted: bool = False):
    cand = {k: v for k, v in _SUIT_T.items() if (k in "hd") == red} or _SUIT_T
    scores = _class_scores(suit_bin, cand, tilted)
    if not scores:
        return None, 0.0
    suit = max(scores, key=scores.get)
    # The two same-colour suits look alike (spade/club, heart/diamond) and
    # template matching gets shaky on a tilted hole card. When the match is a
    # near-tie, decide by solidity instead (club < spade; diamond < heart).
    pair = ("h", "d") if red else ("s", "c")
    if set(pair) <= set(scores) and set(pair) <= set(_SUIT_SOL):
        a, b = pair
        if abs(scores[a] - scores[b]) < _SC_TIE:
            q = _solidity(suit_bin)
            if q is not None:
                suit = a if abs(q - _SUIT_SOL[a]) <= abs(q - _SUIT_SOL[b]) else b
    return suit, scores[suit]


def read_card(img: np.ndarray, tilted: bool = False) -> tuple[str | None, float]:
    """Return (card_str like 'As', confidence 0..1). None if no card present or
    no templates captured yet (so the bot stays cautious until cards are read).
    Pass tilted=True for hole cards (the peel is rotated) to enable rotation
    search; leave False for the upright board (faster, and avoids false matches)."""
    if img.size == 0 or not _is_card_present(img):
        return None, 0.0
    if not _RANK_T or not _SUIT_T:
        return None, 0.0
    rank_zone, suit_zone = split_rank_suit(img)
    rank, rscore = _best_glyph(_binarize_glyph(rank_zone), _RANK_T, tilted)
    suit, sscore = _classify_suit(_binarize_glyph(suit_zone), is_red_suit(suit_zone), tilted)
    if rank and suit:
        return f"{rank}{suit}", round(max(0.0, min(rscore, sscore)), 3)
    return None, 0.0


def _is_card_present(img: np.ndarray) -> bool:
    """Cards are mostly white/bright. Empty seats are dark felt."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return float((gray > 180).mean()) > 0.25
