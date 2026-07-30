"""Leduc Hold'em — the second CFR validation game, one step up from Kuhn.

Leduc is the standard small-but-nontrivial poker benchmark: it has two betting
rounds and a public card, so a correct solver must handle multi-street play,
yet it is small enough to solve exactly and check exploitability against ~0.

Rules implemented here (the canonical Leduc rules):
  * Deck: 6 cards = ranks {J, Q, K} (encoded 0, 1, 2) with TWO copies each.
    Suits are irrelevant to ranking; the only thing that matters is whether a
    private card *pairs* the public card.
  * Both players ante 1. Each is dealt 1 private card (chance).
  * Round 1 betting, bet size 2. Then ONE public card is revealed (chance).
  * Round 2 betting, bet size 4.
  * In each round: at most 2 bets/raises total (an opening bet plus one raise —
    a "raise cap" of one). After a call or a check-check, the round ends.
  * Actions: check / call ('c'), bet / raise ('r'), fold ('f') — fold is only
    legal when facing a bet (i.e. there is a wager to forfeit).
  * Showdown: a player whose private card matches the public card's rank holds a
    PAIR and wins. Otherwise the higher private rank wins. Equal ranks tie and
    the pot is split (utility 0).

State design:
  state = (deal, board, r1, r2)
    deal  -- tuple of dealt private cards, dealt one per player by chance:
             () -> (c0,) -> (c0, c1). len < 2 means we are still dealing.
    board -- the public card, or None until revealed. Revealing it is a chance
             move that happens only once round 1 has closed.
    r1    -- round-1 betting history string (actions in {'c','r','f'}).
    r2    -- round-2 betting history string.
  The whole thing is a small immutable tuple so it doubles as a hashable key for
  any memoization elsewhere (e.g. the exploitability solver's caches).

Utilities are net chips to player 0 (zero-sum). The pot/contribution bookkeeping
is derived from the betting strings rather than tracked separately, which keeps
`apply` trivial and makes the terminal math auditable in one place.
"""
from __future__ import annotations

from .core import Game

CALL, RAISE, FOLD = "c", "r", "f"  # check/call, bet/raise, fold
RANKS = (0, 1, 2)                   # J, Q, K
_RANK_NAMES = {0: "J", 1: "Q", 2: "K", None: "?"}
ANTE = 1
BET_SIZE = {1: 2, 2: 4}            # round -> bet/raise increment
RAISE_CAP = 1                      # one opening bet + one raise per round


class LeducPoker(Game):
    # ---- chance / structure -------------------------------------------------
    def initial_state(self):
        return ((), None, "", "")

    def is_chance(self, state) -> bool:
        deal, board, r1, r2 = state
        if len(deal) < 2:
            return True  # still dealing the two private cards
        # The public card is revealed exactly once, after round 1 closes and
        # the hand is not already over by a fold.
        if board is None and self._round1_closed(r1) and FOLD not in r1:
            return True
        return False

    def chance_outcomes(self, state):
        """Uniform over the remaining physical cards in the 6-card deck.

        Two copies of each rank exist; dealing/ revealing a specific rank
        removes one copy. We enumerate per remaining COPY so probabilities are
        correct (e.g. after one J is dealt, a second J is still possible)."""
        deal, board, r1, r2 = state
        used = list(deal) + ([board] if board is not None else [])
        remaining = []
        for rank in RANKS:
            copies = 2 - used.count(rank)
            remaining.extend([rank] * copies)
        p = 1.0 / len(remaining)
        return [(rank, p) for rank in remaining]

    def apply(self, state, action):
        deal, board, r1, r2 = state
        if len(deal) < 2:
            return (deal + (action,), board, r1, r2)
        if board is None and self._round1_closed(r1) and FOLD not in r1:
            return (deal, action, r1, r2)  # reveal the public card
        # Betting action; route to the active round.
        if board is None or not self._round1_closed(r1):
            return (deal, board, r1 + action, r2)
        return (deal, board, r1, r2 + action)

    # ---- players / actions --------------------------------------------------
    def current_player(self, state) -> int:
        """The player to act in the currently-open betting round.

        Player 0 acts first in BOTH rounds. The number of actions taken so far
        in the open round determines whose turn it is (parity), exactly as in
        Kuhn but per-round."""
        deal, board, r1, r2 = state
        hist = r1 if (board is None or not self._round1_closed(r1)) else r2
        return len(hist) % 2

    def legal_actions(self, state):
        """Legal actions in the open round.

        - If nobody faces a bet (empty history, or a check was just made):
          check ('c') and bet ('r').
        - If facing a bet and the raise cap is not yet reached: call ('c'),
          raise ('r'), fold ('f').
        - If facing a bet at the raise cap: call ('c') or fold ('f') only.
        """
        deal, board, r1, r2 = state
        hist = r1 if (board is None or not self._round1_closed(r1)) else r2
        raises = hist.count(RAISE)
        facing_bet = hist.endswith(RAISE)
        if not facing_bet:
            return [CALL, RAISE]                 # check or open a bet
        if raises < RAISE_CAP + 1:               # one open + up to one re-raise
            return [CALL, RAISE, FOLD]           # call, raise, or fold
        return [CALL, FOLD]                      # capped: call or fold only

    def infoset_key(self, state) -> str:
        """What the acting player knows: their private card, the public card (if
        revealed), and the full public betting history of both rounds.

        Format: "<priv>|<board>|<r1>/<r2>" e.g. "K|Q|cr/r". The board is shown
        only once revealed; before that it is '?'. Both players share the same
        betting history (it is public), so the only private component is the
        actor's own card."""
        deal, board, r1, r2 = state
        priv = _RANK_NAMES[deal[self.current_player(state)]]
        pub = _RANK_NAMES[board]
        return f"{priv}|{pub}|{r1}/{r2}"

    # ---- terminal / payoffs -------------------------------------------------
    def is_terminal(self, state) -> bool:
        deal, board, r1, r2 = state
        if len(deal) < 2:
            return False
        if FOLD in r1:
            return True                      # someone folded in round 1
        if FOLD in r2:
            return True                      # someone folded in round 2
        # Otherwise the hand ends only after round 2 betting closes (which
        # requires the board to be out).
        return board is not None and self._round_closed(r2)

    def utility_p0(self, state) -> float:
        """Net chips won by player 0 (zero-sum)."""
        deal, board, r1, r2 = state
        c0, c1 = deal
        contrib0, contrib1 = self._contributions(state)

        # Fold cases: the folder loses what they put in; the other wins it.
        if FOLD in r1:
            # Only one bet may precede a fold in round 1; the folder is the one
            # who just acted FOLD, i.e. the player whose turn produced 'f'.
            folder = (len(r1) - 1) % 2
            return -contrib0 if folder == 0 else contrib1
        if FOLD in r2:
            folder = (len(r2) - 1) % 2
            return -contrib0 if folder == 0 else contrib1

        # Showdown: compare hands; winner takes their opponent's contribution.
        w = self._showdown_winner(c0, c1, board)
        if w == 0:
            return contrib1                  # win opponent's stake
        if w == 1:
            return -contrib0
        return 0.0                           # tie: split, net zero

    # ---- helpers ------------------------------------------------------------
    def _round_closed(self, hist: str) -> bool:
        """A betting round is closed once both players have acted to settle it:
        a check-check ('cc' with no bet), or any call that follows a bet
        (history ends in a call while containing a raise), or a fold."""
        if not hist:
            return False
        if FOLD in hist:
            return True
        if RAISE not in hist:
            return hist == CALL + CALL       # check-check ends the round
        # There was a bet/raise; a trailing call (not a raise) closes it.
        return hist.endswith(CALL)

    def _round1_closed(self, r1: str) -> bool:
        return self._round_closed(r1)

    def _contributions(self, state) -> tuple[float, float]:
        """Chips each player has put in the pot: ante + round-1 wagers +
        round-2 wagers. Derived purely from the betting strings.

        Within a round, each RAISE adds one BET_SIZE increment on top of the
        amount needed to match. We reconstruct the running bet faced and each
        player's committed amount by replaying the action string."""
        deal, board, r1, r2 = state
        c = [float(ANTE), float(ANTE)]
        for rnd, hist in ((1, r1), (2, r2)):
            self._apply_round_contrib(c, rnd, hist)
        return c[0], c[1]

    def _apply_round_contrib(self, c: list[float], rnd: int, hist: str) -> None:
        """Replay one round's betting, updating committed chips c[player].

        Model: `to_call` is the extra a player must add to match the current
        wager level for the round. A RAISE first matches `to_call`, then adds a
        fresh BET_SIZE increment (and the opponent now owes that). A CALL just
        matches `to_call`. A FOLD adds nothing further."""
        bet = BET_SIZE[rnd]
        committed_this_round = [0.0, 0.0]
        level = 0.0          # current required commitment in this round
        for k, action in enumerate(hist):
            player = k % 2
            if action == FOLD:
                break
            to_call = level - committed_this_round[player]
            if action == CALL:
                committed_this_round[player] += to_call
            elif action == RAISE:
                committed_this_round[player] += to_call + bet
                level = committed_this_round[player]
        c[0] += committed_this_round[0]
        c[1] += committed_this_round[1]

    def _showdown_winner(self, c0: int, c1: int, board: int):
        """0 if player 0 wins, 1 if player 1 wins, None for a tie.

        Pairing the board beats any non-pair; otherwise the higher private rank
        wins; equal ranks tie."""
        p0_pair = (c0 == board)
        p1_pair = (c1 == board)
        if p0_pair != p1_pair:
            return 0 if p0_pair else 1
        # Neither pairs, or (impossible with one board card) both pair: compare
        # ranks. Both-pair cannot happen with a single board card unless c0==c1,
        # which is the tie branch anyway.
        if c0 > c1:
            return 0
        if c1 > c0:
            return 1
        return None
