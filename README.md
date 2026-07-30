# Poker Bot — screen-reading layer (bot-vs-bot arena)

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white) ![OpenCV](https://img.shields.io/badge/Computer%20Vision-OpenCV-5C3EE8?logo=opencv&logoColor=white) ![Tesseract](https://img.shields.io/badge/OCR-Tesseract-5C2D91) ![ADB](https://img.shields.io/badge/Automation-ADB-3DDC84?logo=android&logoColor=white)

Target: a **bot-only** desktop poker arena (5-max No-Limit Hold'em). This stage
builds the **eyes**: capture the table, read cards / pot / stacks / bets into a
structured `GameState`. No clicking yet — we prove the bot *sees* correctly
before it acts. Strategy (CFR/GTO) comes after.

The arena runs as an **Android app in BlueStacks**. We capture and act over
**ADB**: `screencap` grabs the pure Android framebuffer (no BlueStacks chrome,
no overlapping desktop windows) and `input tap` clicks directly in the app
(no mouse movement, no focus needed). The captured frame *is* the tap
coordinate space, so a calibrated ratio maps 1:1 to a tap.

## Pipeline

```
adb screencap (pokerbot/adb.py: AdbDevice.grab)
   -> crop named ratio-regions (regions.py, calibrated via calibrate.py)
   -> OCR numbers + recognize cards (vision.py)
   -> structured GameState (state.py)
   -> printed live by watch.py   <-- you are here
   -> (later) decision -> AdbDevice.tap_region
```

## Setup

1. Python deps:
   ```
   pip install -r requirements.txt
   ```
2. **Tesseract OCR** binary (separate from the pip package), reads numbers:
   ```
   winget install --id UB-Mannheim.TesseractOCR
   ```
   Auto-found at the default install path, or set `TESSERACT_CMD`.
3. **ADB**: BlueStacks → Settings → Advanced → enable **Android Debug Bridge**.
   Install Android platform-tools (`adb`) — recommended to `C:\platform-tools\`
   — or set `ADB_PATH` to a full `adb.exe`. (The BlueStacks-bundled `HD-Adb.exe`
   can fail on `screencap` when another adb-server version is running, so a
   real platform-tools adb is preferred.) Default device: `127.0.0.1:5555`.

## Use

1. **Calibrate** (one time per table layout). The your-turn / betting view (big
   hole cards + sizing slider + Fold/Call/Raise) only shows for a few seconds
   while your timer runs, so calibrate on a **frozen frame**: the instant it's
   your turn, freeze it, then box at your leisure.
   ```
   python grab.py                                   # freeze -> config/calib/calib_frame.png
   python calibrate.py --image config/calib/calib_frame.png
   ```
   (Or `python calibrate.py` to grab live, with **r**=retake.) Drag a box around
   each prompted element. Keys: **drag**, **ENTER**=save, **s**=skip,
   **r**=reload the frame, **ESC**=clear. Seats are ordered **seat 0 = hero,
   then clockwise**. Saves ratio-regions to `config/regions.json`. Background art
   changes per stake but element positions don't, so one calibration serves every
   room with the same seat layout; a different format (9-max/heads-up) needs its
   own.

   To redo only some regions later (without redrawing everything):
   ```
   python calibrate.py --image <frame> --only missing,board4,board5
   ```
   `--only` keeps every other saved region; `missing` expands to all un-set
   sections, `board1..board5` retake a single community card.

   When one screenshot can't show everything (the **dealer button** sits at a
   different seat each hand), grab several frames and flip between them with
   **n**/**p** while boxing:
   ```
   python grab.py --multi      # run at a few different hands -> config/calib/frames/00.png, 01.png, ...
   python calibrate.py --frames config/calib/frames --only missing,board4,board5
   ```

   **Whose turn is it?** detected from the **bet-sizing slider** — that tan/gold
   panel only renders on your turn (when it's not, that area shows the blue
   card-backs). Box the whole panel as `bet_slider`; it's more reliable than the
   `turn_indicator` ring, which is now optional.

2. **Watch** — verify the bot reads the table correctly:
   ```
   python watch.py --fps 2
   ```
   It prints the detected state every frame. Fix any mis-read region by
   re-running calibrate.

## Accuracy notes

- **Card recognition** splits each card into its **rank glyph** (top) and **suit
  glyph** (bottom) and matches each by **shape** against templates captured from
  your client. This handles a **2-color deck** (where colour can't separate
  spade from club); colour only narrows red-vs-black, then the symbol's shape
  decides. Capture templates once with `grab_templates.py` (13 ranks + 4 suits =
  all 52 cards):
  ```
  python grab_templates.py --board "Qs 6c 6h"        # label what's on the board
  python grab_templates.py --hole "7d Ks" --board "Qs 6c 6h Td Ac"
  ```
  Run it over a few hands; it prints coverage (which ranks/suits are still
  missing). Templates land in `config/card_templates/{ranks,suits}/`. Until they
  exist, `read_card` returns low confidence so the bot stays cautious.
- **Hole cards** are an angled peel; the matcher bbox-normalizes each glyph and
  does a small rotation search (hole cards only) so tilted cards match upright
  templates. Spade/club and heart/diamond ties are broken by shape (solidity).
- `GameState.confidence` reports the weakest card read — the decision layer
  refuses to act (or folds) when confidence is low.

### Growing the template set while it plays (AFK)

The bot can harvest its own training data. Run with `--collect` and it saves the
raw crop of any card it reads with **low confidence or can't recognize** (it
skips cards it's already sure about, and de-dupes a card that sits on the board
all hand). Let the game run AFK and it piles up diverse hole/board samples:
```
python watch.py --collect          # read-only, just harvest
python play.py  --collect          # harvest while it plays
```
Then name them (grouped by the bot's guess, one keystroke to confirm a batch):
```
python label_templates.py
```
Labeled crops become rank+suit templates, so the **next** time that card appears
it's recognized confidently — recognition improves the more it plays. When you've
gathered a lot, merge near-identical templates so matching stays fast:
```
python dedup_templates.py           # dry run
python dedup_templates.py --apply   # keep a diverse few per class
```

## Decision engine (`engine/`)

The strategy brain — fully built and tested, independent of the screen-reader.

```
engine/
  cards.py       # card parsing + 52-card deck
  evaluator.py   # correct 5/7-card hand ranking (comparable tuples)
  equity.py      # Monte Carlo equity vs N opponents + pot-odds helper
  policy.py      # decide(Spot) -> Decision: equity + pot odds + position + sizing
  types.py       # Spot (input) and Decision (output)
  __init__.py    # PokerEngine facade
```

Use it directly:
```python
from engine import PokerEngine, Spot
eng = PokerEngine()
d = eng.decide(Spot(hero=['As','Ks'], board=['Ah','Kd','2c'],
                    pot=120, to_call=60, num_opponents=1,
                    hero_stack=900, big_blind=10, in_position=True))
print(d)   # RAISE 217  (eq 94%, need 33%) - flop: ... raise for value
```

It returns an action + sizing + equity + a plain-English rationale (usable as a
**suggestion** or for auto-play). It's an equity-based heuristic (not GTO yet),
but plays sound poker; a CFR/GTO solver can later replace `policy.decide()`
behind the same `Spot -> Decision` signature. Opponents are modeled as random
hands for now (slightly loose) — per-opponent ranges are a future upgrade.

Tests: `python -m tests.test_engine` (32 checks: evaluator ordering/kickers,
equity vs known spots, policy behavior).

## GTO solver (`cfr/`) — the real strategy work

A correct, game-agnostic **Counterfactual Regret Minimization** engine — the
algorithm family behind Libratus/Pluribus. Built correctness-first and
**validated on Kuhn poker's known solution** before scaling to anything bigger.

```
cfr/
  core.py    # generic CFR trainer + InfoSet (regret matching). Game-agnostic.
  kuhn.py    # Kuhn poker (the canonical solved game, for validation)
```

```
python solve_kuhn.py            # solve & print the equilibrium
python -m tests.test_cfr        # 12 checks vs the KNOWN solution
```

Verified: converges to game value **−1/18** and reproduces the textbook Kuhn
equilibrium (King always calls, Jack folds, Queen calls 1/3, bluff law
P(bet|K)=3·P(bet|J)). A new game (Leduc, abstracted NLHE) reuses `CFRTrainer`
unchanged by implementing the `Game` interface.

**The road to a 5-max NLHE GTO bot:**

- [x] Correct generic CFR engine, validated on Kuhn (`cfr/`)
- [x] Leduc Hold'em (`cfr/leduc.py`) — exploitability 0.003, 288 infosets
- [x] Monte Carlo CFR, external sampling (`cfr/mccfr.py`) — scales past tiny games
- [x] Generic best-response / exploitability tool (`cfr/exploitability.py`)
- [x] Card + bet abstraction on REAL NLHE: heads-up push/fold (`holdem/`)
- [x] Trained blueprint + validation vs known Nash push/fold ranges
- [x] Multi-stack push/fold family (`holdem/multistack.py`) — 5..20bb, deeper=>tighter
- [x] First postflop bet-size abstraction (`holdem/postflop.py`), exploitability ~0
- [x] Map blueprints back into the bot (`pokerbot/brain.py` short-stack spots)
- [ ] **Scale-up (compute-gated):** multi-street + 5-max, larger blueprints.
      Framework is in place; this is training cost, not missing code.

```
holdem/
  canon.py       # 169-class card abstraction
  pushfold.py    # heads-up push/fold NLHE game
  blueprint.py   # train + lookup one stack;  config/pushfold_blueprint.json
  multistack.py  # family of blueprints by stack;  config/pushfold/{n}bb.json
  postflop.py    # single-street bucket+bet-size abstraction (exact-solvable)
```
```
python solve_pushfold.py                 # train+save one stack, print range grid
python -c "from holdem.multistack import train_all; train_all()"   # the family
python -m tests.test_pushfold            # vs known Nash (11 checks)
python -m tests.test_multistack          # cross-stack monotonicity
python -m tests.test_postflop            # bet-size abstraction, exploitability ~0
```

The heuristic `engine/` stays useful throughout: baseline opponent + showdown
evaluator for measuring the CFR bot.

## Running the bot (`play.py`)

`Brain.decide(GameState)` maps the scraped state onto a `Spot` and routes:
short-stack heads-up preflop -> the **GTO push/fold blueprint** (nearest stack
from the family); everything else -> the equity heuristic. It refuses to act on
low-confidence reads. The scraper now supplies position (dealer button),
live-opponent count, street, and a min-raise default.

```
python play.py                  # SUGGEST-ONLY (dry-run): prints decisions
python play.py --act --bb 50    # actually tap fold/call/raise via ADB
```

Safety: dry-run by default; acts only on your turn with high read confidence;
debounced to one action per turn.

### Opponent modeling & exploitation

The bot learns how opponents play and deviates to punish them — on top of the
sound GTO/heuristic baseline.

```
pokerbot/
  opponents.py    # per-player stats (VPIP/PFR/limp/AF/fold-to-bet/bluffs) + tendencies
  handtracker.py  # infer opponents' actions from frame-to-frame changes (feeds the model)
  exploit.py      # adjust the decision from the read
```

Stats use Bayesian priors so a 2-hand sample stays "average"; tendencies are
sample-gated. Adjustments (frequency-controlled, so it stays balanced):
- **Steal limped pots** vs a passive table (e.g. everyone limps -> sometimes raise).
- **Bluff** opponents who fold too much.
- **Bluff-catch** opponents who over-bluff.
- **Stop bluffing** calling stations (check/call instead).

Profiles persist to `config/opponents.json`, so reads carry across sessions
(`--reset-opponents` to start fresh, `--no-exploit` to disable). Tests:
`test_opponents`, `test_exploit`, `test_handtracker` (34 checks).

## Next steps

- [ ] Capture card templates for reliable card recognition (biggest read risk)
- [ ] Per-client bet-SIZE UI for raises (slider/preset taps) in `actions.py`
- [ ] Multi-street + 5-max GTO (compute-gated); per-opponent ranges
```
