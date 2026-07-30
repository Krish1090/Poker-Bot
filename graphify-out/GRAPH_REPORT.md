# Graph Report - .  (2026-07-05)

## Corpus Check
- Large corpus: 115 files · ~578,601 words. Semantic extraction will be expensive (many Claude tokens). Consider running on a subfolder.

## Summary
- 578 nodes · 1087 edges · 34 communities (26 shown, 8 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 42 edges (avg confidence: 0.59)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Calibration & ADB Capture|Calibration & ADB Capture]]
- [[_COMMUNITY_PushFold Blueprints|Push/Fold Blueprints]]
- [[_COMMUNITY_Decision Brain & Routing|Decision Brain & Routing]]
- [[_COMMUNITY_State Reader & Template Harvest|State Reader & Template Harvest]]
- [[_COMMUNITY_Equity Decision Engine|Equity Decision Engine]]
- [[_COMMUNITY_Card Vision & Recognition|Card Vision & Recognition]]
- [[_COMMUNITY_Kuhn Poker (CFR Validation)|Kuhn Poker (CFR Validation)]]
- [[_COMMUNITY_Opponent Model Stats|Opponent Model Stats]]
- [[_COMMUNITY_Leduc Hold'em Game|Leduc Hold'em Game]]
- [[_COMMUNITY_CFR Trainer & Exploitability|CFR Trainer & Exploitability]]
- [[_COMMUNITY_CFR Algorithm & Game Interface|CFR Algorithm & Game Interface]]
- [[_COMMUNITY_CFR Core & InfoSets|CFR Core & InfoSets]]
- [[_COMMUNITY_Monte Carlo CFR|Monte Carlo CFR]]
- [[_COMMUNITY_BlueStacks Screen Capture|BlueStacks Screen Capture]]
- [[_COMMUNITY_Postflop Bucket Abstraction|Postflop Bucket Abstraction]]
- [[_COMMUNITY_CFR Concepts (docs)|CFR Concepts (docs)]]
- [[_COMMUNITY_Opponent Table Model|Opponent Table Model]]
- [[_COMMUNITY_Hand Action Tracker|Hand Action Tracker]]
- [[_COMMUNITY_Table Profile Tendencies|Table Profile Tendencies]]
- [[_COMMUNITY_Template Labeling Tool|Template Labeling Tool]]
- [[_COMMUNITY_Opponent Modeling Tests|Opponent Modeling Tests]]
- [[_COMMUNITY_Decision Engine Concepts (docs)|Decision Engine Concepts (docs)]]
- [[_COMMUNITY_Template Harvest Concepts (docs)|Template Harvest Concepts (docs)]]
- [[_COMMUNITY_Postflop Solver Tests|Postflop Solver Tests]]
- [[_COMMUNITY_Bot Arena & Platform (docs)|Bot Arena & Platform (docs)]]
- [[_COMMUNITY_Vision Stack Concepts (docs)|Vision Stack Concepts (docs)]]
- [[_COMMUNITY_Calibration Concepts (docs)|Calibration Concepts (docs)]]
- [[_COMMUNITY_Exploitation Concepts (docs)|Exploitation Concepts (docs)]]
- [[_COMMUNITY_Strategy Averaging|Strategy Averaging]]
- [[_COMMUNITY_Calling-Station Detection|Calling-Station Detection]]
- [[_COMMUNITY_Screen-Capture Dep (mss)|Screen-Capture Dep (mss)]]
- [[_COMMUNITY_NumPy Dependency|NumPy Dependency]]
- [[_COMMUNITY_Pillow Dependency|Pillow Dependency]]

## God Nodes (most connected - your core abstractions)
1. `Game` - 28 edges
2. `AdbDevice` - 28 edges
3. `OpponentModel` - 25 edges
4. `Spot` - 22 edges
5. `TableLayout` - 19 edges
6. `CFRTrainer` - 18 edges
7. `Blueprint` - 18 edges
8. `LeducPoker` - 17 edges
9. `MCCFRTrainer` - 17 edges
10. `KuhnPoker` - 16 edges

## Surprising Connections (you probably didn't know these)
- `PostflopBuckets` --uses--> `Game`  [INFERRED]
  holdem/postflop.py → cfr/core.py
- `PushFold` --uses--> `Game`  [INFERRED]
  holdem/pushfold.py → cfr/core.py
- `Blueprint` --uses--> `MCCFRTrainer`  [INFERRED]
  holdem/blueprint.py → cfr/mccfr.py
- `Brain` --uses--> `Blueprint`  [INFERRED]
  pokerbot/brain.py → holdem/blueprint.py
- `Brain` --uses--> `MultiStackBlueprint`  [INFERRED]
  pokerbot/brain.py → holdem/multistack.py

## Import Cycles
- 1-file cycle: `engine/__init__.py -> engine/__init__.py`

## Hyperedges (group relationships)
- **Screen-reading pipeline: capture -> crop -> recognize -> GameState** — readme_adbdevice, readme_regions, readme_vision, readme_gamestate, readme_watch [EXTRACTED 0.90]
- **CFR -> blueprint -> brain strategy flow** — readme_cfrtrainer, readme_pushfold, readme_blueprint, readme_multistack, readme_brain [EXTRACTED 0.90]
- **Opponent modeling & exploitation loop** — readme_handtracker, readme_opponents, readme_exploit, readme_brain [EXTRACTED 0.85]

## Communities (34 total, 8 thin omitted)

### Community 0 - "Calibration & ADB Capture"
Cohesion: 0.05
Nodes (34): BoxDrawer, calibrate_section(), _fit(), _is_empty(), main(), _missing_sections(), MultiStillSource, pick() (+26 more)

### Community 1 - "Push/Fold Blueprints"
Cohesion: 0.05
Nodes (26): Blueprint, Train and use a push/fold blueprint (the trained GTO strategy).  Training drives, Solve heads-up push/fold at the given effective stack via MCCFR., train_pushfold(), canonical(), Card, Card abstraction for hold'em hole cards.  The 1326 possible 2-card combos collap, Canonical class key: 'AA', 'AKs', 'AKo', 'T9s', '72o', ... (+18 more)

### Community 2 - "Decision Brain & Routing"
Cohesion: 0.08
Nodes (26): PokerEngine, Thin facade so callers don't import submodules directly., Human-readable suggestion line (for an assist/overlay mode)., _cap_to_stack(), Clamp a commit to the stack; flag all-in., Decision, Input/output types for the decision engine.  `Spot` is the normalized situatio, Spot (+18 more)

### Community 3 - "State Reader & Template Harvest"
Cohesion: 0.07
Nodes (30): _coverage(), _ingest(), main(), Path, Capture rank/suit card templates from this poker client.  Card recognition match, _save_glyph(), crop_ratio(), Screen capture for the poker client running in BlueStacks.  Ported from the prov (+22 more)

### Community 4 - "Equity Decision Engine"
Cohesion: 0.11
Nodes (33): full_deck(), parse(), parse_many(), Card, Card representation and the 52-card deck.  Cards are 2-char strings: rank in '23, Accept a list/str of cards: ['As','Kd'] or 'As Kd' or 'AsKd'., All cards not in `dead` (an iterable of Card tuples)., remaining_deck() (+25 more)

### Community 5 - "Card Vision & Recognition"
Cohesion: 0.10
Nodes (35): _dedup_dir(), main(), Merge near-identical card templates so matching stays fast.  More samples per ra, configure_tesseract(), Runtime config: point pytesseract at the Tesseract binary if needed.  On Windows, Make sure pytesseract can find the binary. Returns True if found., _best_glyph(), _binarize_glyph() (+27 more)

### Community 6 - "Kuhn Poker (CFR Validation)"
Cohesion: 0.10
Nodes (11): KuhnPoker, Kuhn poker — the canonical CFR validation game.  Rules: 3-card deck (J<Q<K = 0<1, label(), main(), Solve Kuhn poker with CFR and print the equilibrium. Sanity/demo runner.      py, check(), near(), Validate the CFR engine against Kuhn poker's KNOWN solution.  If these pass, the (+3 more)

### Community 7 - "Opponent Model Stats"
Cohesion: 0.10
Nodes (9): OpponentModel, Loose-passive / limpy: plays hands but rarely raises., Folds too much to bets -> good to bluff/steal., Maniac/over-bluffer -> bluff-catch wider, don't bluff into them., bluffy_model(), foldy_model(), passive_model(), Exploitative adjustments: each rule fires in the right spot, value preserved. (+1 more)

### Community 8 - "Leduc Hold'em Game"
Cohesion: 0.12
Nodes (10): LeducPoker, Legal actions in the open round.          - If nobody faces a bet (empty history, What the acting player knows: their private card, the public card (if         re, Net chips won by player 0 (zero-sum)., A betting round is closed once both players have acted to settle it:         a c, Chips each player has put in the pot: ante + round-1 wagers +         round-2 wa, Replay one round's betting, updating committed chips c[player].          Model:, 0 if player 0 wins, 1 if player 1 wins, None for a tie.          Pairing the boa (+2 more)

### Community 9 - "CFR Trainer & Exploitability"
Cohesion: 0.18
Nodes (9): CFRTrainer, Run CFR. Returns the game value (player 0) under the AVERAGE         strategy, c, best_response_value(), exploitability(), Best-response and exploitability for any `Game`.  Exploitability measures how fa, Two-player zero-sum exploitability of the average strategy profile.      = (BR v, Expected value to `br_player` of best-responding to the opponent's     average s, Validate the generic best-response / exploitability calculator on Kuhn.  Kuhn's (+1 more)

### Community 10 - "CFR Algorithm & Game Interface"
Cohesion: 0.21
Nodes (7): Game, Recurse, returning expected utility to player 0.         reach = [reach_p0, reac, A 2-player zero-sum extensive-form game with chance nodes.      A `state` is any, Terminal utility to player 0 (net chips)., [(action, probability), ...] summing to 1 at a chance node., 0 or 1, at a decision node., Key identifying what the ACTING player knows (their card + public         histor

### Community 11 - "CFR Core & InfoSets"
Cohesion: 0.16
Nodes (8): ABC, InfoSet, Counterfactual Regret Minimization (CFR) — the real GTO engine.  This is game-ag, Regret + average-strategy accumulators for one information set., Current strategy via regret matching (positive regrets, normalized)., CFR (counterfactual regret minimization) — the GTO solver core.      from cfr im, Leduc Hold'em — the second CFR validation game, one step up from Kuhn.  Leduc is, Monte Carlo CFR — external-sampling variant (Lanctot et al. 2009).  Why this exi

### Community 12 - "Monte Carlo CFR"
Cohesion: 0.19
Nodes (7): MCCFRTrainer, Random, Run external-sampling MCCFR, alternating the traverser each         iteration so, infoset_key -> {action: probability} under the average strategy., External-sampling Monte Carlo CFR trainer.      Reuses `InfoSet` from the vanill, Sample an index from a probability vector. Robust to tiny rounding         drift, Recurse, returning the sampled counterfactual value to `traverser`.          Reg

### Community 13 - "BlueStacks Screen Capture"
Cohesion: 0.22
Nodes (6): ndarray, Capture the game area as a BGR numpy array.          raise_window=True restores, Restore from minimized + raise BlueStacks above other windows., Locate BlueStacks and grab fast screenshots of its game area., Find the emulator window; use the Keymap Overlay client rect as the         game, ScreenCapture

### Community 15 - "CFR Concepts (docs)"
Cohesion: 0.22
Nodes (11): 169-class Card Abstraction (holdem/canon.py), CFR Solver (cfr/), CFRTrainer + InfoSet (cfr/core.py), Exploitability/Best-Response Tool (cfr/exploitability.py), Game Interface (abstraction contract), NLHE Abstraction (holdem/), Kuhn Poker Validation (cfr/kuhn.py), Leduc Hold'em (cfr/leduc.py) (+3 more)

### Community 16 - "Opponent Table Model"
Cohesion: 0.24
Nodes (4): main(), All opponents seen this session, keyed by player name., TableModel, Opponent model: stat accumulation, tendency classification, persistence.

### Community 18 - "Table Profile Tendencies"
Cohesion: 0.22
Nodes (3): _avg(), A summarized read over a set of opponents, for the exploit layer., TableProfile

### Community 19 - "Template Labeling Tool"
Cohesion: 0.42
Nodes (8): _guess_of(), _ingest(), main(), _montage(), Path, Name the card crops the bot harvested (collector.py) and fold them into the temp, _save_glyph(), _show()

### Community 20 - "Opponent Modeling Tests"
Cohesion: 0.25
Nodes (5): Infer opponents' actions from frame-to-frame GameState changes.  The bot only se, Opponent modeling: learn how each player behaves, to exploit them later.  We acc, frame(), HandTracker: reconstruct opponent actions from a synthetic frame sequence., s = (bet, active) per seat; hero is seat 0.

### Community 21 - "Decision Engine Concepts (docs)"
Cohesion: 0.28
Nodes (9): Blueprint train+lookup (holdem/blueprint.py), Brain.decide (pokerbot/brain.py), Decision Engine (engine/), Monte Carlo Equity (engine/equity.py), Hand Evaluator (engine/evaluator.py), Multi-stack Blueprint Family (holdem/multistack.py), PokerEngine facade, Policy decide(Spot) (engine/policy.py) (+1 more)

### Community 22 - "Template Harvest Concepts (docs)"
Cohesion: 0.29
Nodes (8): Card Templates (ranks/suits), GameState.confidence (weakest card read), Template Dedup (dedup_templates.py), GameState (state.py), Template Capture (grab_templates.py), Template Labeling (label_templates.py), AFK Template Harvesting (--collect), Watch Tool (watch.py)

### Community 24 - "Bot Arena & Platform (docs)"
Cohesion: 0.33
Nodes (6): ADB Capture/Act Layer (screencap + input tap), BlueStacks Android App Host, Bot-only Poker Arena (5-max NLHE), Poker Bot (bot-vs-bot arena), pyautogui (click fallback), pywin32 (Win32 API)

### Community 25 - "Vision Stack Concepts (docs)"
Cohesion: 0.40
Nodes (6): Card Recognition (rank+suit shape matching), OCR Number Reading (Tesseract/pytesseract), read_card matcher, Vision Layer (vision.py), opencv-python, pytesseract

### Community 26 - "Calibration Concepts (docs)"
Cohesion: 0.40
Nodes (5): AdbDevice (pokerbot/adb.py), Bet-Sizing Slider Turn Detection, Calibration Tool (calibrate.py), Frame Grab Tool (grab.py), Named Ratio-Regions (regions.py)

### Community 27 - "Exploitation Concepts (docs)"
Cohesion: 0.40
Nodes (5): Bayesian Priors for Opponent Stats, Exploitation Adjuster (pokerbot/exploit.py), Hand Tracker (pokerbot/handtracker.py), Opponent Stats Model (pokerbot/opponents.py), Bot Runner (play.py)

## Knowledge Gaps
- **17 isolated node(s):** `Poker Bot (bot-vs-bot arena)`, `Frame Grab Tool (grab.py)`, `Template Capture (grab_templates.py)`, `Template Dedup (dedup_templates.py)`, `Hand Evaluator (engine/evaluator.py)` (+12 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **8 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Game` connect `CFR Algorithm & Game Interface` to `Push/Fold Blueprints`, `Kuhn Poker (CFR Validation)`, `Leduc Hold'em Game`, `CFR Trainer & Exploitability`, `CFR Core & InfoSets`, `Monte Carlo CFR`, `Postflop Bucket Abstraction`, `Postflop Solver Tests`?**
  _High betweenness centrality (0.189) - this node is a cross-community bridge._
- **Why does `Blueprint` connect `Push/Fold Blueprints` to `Decision Brain & Routing`, `Monte Carlo CFR`?**
  _High betweenness centrality (0.142) - this node is a cross-community bridge._
- **Why does `MCCFRTrainer` connect `Monte Carlo CFR` to `Push/Fold Blueprints`, `CFR Algorithm & Game Interface`, `CFR Core & InfoSets`, `Kuhn Poker (CFR Validation)`?**
  _High betweenness centrality (0.127) - this node is a cross-community bridge._
- **Are the 5 inferred relationships involving `Game` (e.g. with `KuhnPoker` and `LeducPoker`) actually correct?**
  _`Game` has 5 INFERRED edges - model-reasoned connections that need verification._
- **Are the 4 inferred relationships involving `AdbDevice` (e.g. with `BoxDrawer` and `MultiStillSource`) actually correct?**
  _`AdbDevice` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `Spot` (e.g. with `PokerEngine` and `ExploitConfig`) actually correct?**
  _`Spot` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 7 inferred relationships involving `TableLayout` (e.g. with `BoxDrawer` and `MultiStillSource`) actually correct?**
  _`TableLayout` has 7 INFERRED edges - model-reasoned connections that need verification._