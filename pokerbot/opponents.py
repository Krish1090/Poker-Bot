"""Opponent modeling: learn how each player behaves, to exploit them later.

We accumulate the standard poker "HUD" stats per opponent across hands, then
derive coarse TENDENCIES the decision layer can act on. Every rate is computed
with a Bayesian-style prior (pseudo-counts), so a player with 2 hands looks
"average" rather than triggering a wild adjustment — the read only sharpens as
evidence accumulates.

Stats tracked per opponent:
  vpip  - voluntarily put money in pot (looseness)
  pfr   - preflop raise (preflop aggression)
  limp  - preflop open-limp (passive looseness)
  af    - aggression factor = (bets+raises)/calls postflop
  fold_to_bet - how often they fold facing a bet (steal/bluff target)
  bluffs - times they bet/raised then showed a weak hand at showdown
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

# how much evidence before a tendency is treated as "real"
MIN_HANDS = 12
MIN_BET_FACED = 6

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "opponents.json"


@dataclass
class OpponentModel:
    name: str
    hands: int = 0
    vpip: int = 0
    pfr: int = 0
    limp: int = 0
    bets_raises: int = 0      # postflop aggressive actions
    calls: int = 0            # postflop passive actions
    bets_faced: int = 0       # times facing a bet (could fold)
    folds_to_bet: int = 0
    showdowns: int = 0
    bluffs: int = 0           # aggressor at showdown with a weak hand

    # -- rate accessors (with priors so small samples regress to average) --
    def _rate(self, num, den, prior, weight):
        return (num + prior * weight) / (den + weight)

    @property
    def vpip_rate(self):
        return self._rate(self.vpip, self.hands, 0.25, 10)

    @property
    def pfr_rate(self):
        return self._rate(self.pfr, self.hands, 0.12, 10)

    @property
    def limp_rate(self):
        return self._rate(self.limp, self.hands, 0.10, 10)

    @property
    def fold_to_bet_rate(self):
        return self._rate(self.folds_to_bet, self.bets_faced, 0.45, 8)

    @property
    def af(self):
        # +1/+1 prior keeps it finite and near "neutral" when unseen
        return (self.bets_raises + 1.0) / (self.calls + 1.0)

    # -- tendency flags (sample-gated) -------------------------------------
    @property
    def reliable(self):
        return self.hands >= MIN_HANDS

    @property
    def passive(self):
        """Loose-passive / limpy: plays hands but rarely raises."""
        return self.reliable and self.pfr_rate < 0.10 and self.limp_rate > 0.25

    @property
    def foldy(self):
        """Folds too much to bets -> good to bluff/steal."""
        return self.bets_faced >= MIN_BET_FACED and self.fold_to_bet_rate > 0.62

    @property
    def station(self):
        """Calling station: rarely folds, low aggression -> value bet, don't bluff."""
        return (self.bets_faced >= MIN_BET_FACED
                and self.fold_to_bet_rate < 0.30 and self.af < 1.2)

    @property
    def bluffy(self):
        """Maniac/over-bluffer -> bluff-catch wider, don't bluff into them."""
        return (self.reliable and self.af > 2.8) or self.bluffs >= 2

    # -- updates -----------------------------------------------------------
    def note_hand(self):
        self.hands += 1

    def note_preflop(self, *, voluntary: bool, raised: bool, limped: bool):
        if voluntary:
            self.vpip += 1
        if raised:
            self.pfr += 1
        if limped:
            self.limp += 1

    def note_postflop(self, aggressive: bool):
        if aggressive:
            self.bets_raises += 1
        else:
            self.calls += 1

    def note_faced_bet(self, folded: bool):
        self.bets_faced += 1
        if folded:
            self.folds_to_bet += 1

    def note_showdown(self, was_aggressor: bool, hand_strength: float):
        self.showdowns += 1
        # bet/raised the hand but showed sub-average strength -> a bluff
        if was_aggressor and hand_strength < 0.35:
            self.bluffs += 1


@dataclass
class TableModel:
    """All opponents seen this session, keyed by player name."""
    players: dict = field(default_factory=dict)

    def get(self, name: str) -> OpponentModel:
        m = self.players.get(name)
        if m is None:
            m = self.players[name] = OpponentModel(name=name)
        return m

    # aggregate read over the currently-relevant opponents
    def profile(self, names) -> "TableProfile":
        models = [self.get(n) for n in names] or []
        return TableProfile(models)

    # -- persistence -------------------------------------------------------
    def save(self, path=DEFAULT_PATH):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(
            {n: asdict(m) for n, m in self.players.items()}, indent=2))

    @classmethod
    def load(cls, path=DEFAULT_PATH) -> "TableModel":
        p = Path(path)
        if not p.exists():
            return cls()
        raw = json.loads(p.read_text())
        return cls(players={n: OpponentModel(**d) for n, d in raw.items()})


@dataclass
class TableProfile:
    """A summarized read over a set of opponents, for the exploit layer."""
    models: list

    @property
    def n(self):
        return len(self.models)

    @property
    def avg_fold_to_bet(self):
        return _avg([m.fold_to_bet_rate for m in self.models], 0.45)

    @property
    def avg_pfr(self):
        return _avg([m.pfr_rate for m in self.models], 0.12)

    @property
    def all_passive(self):
        return self.n > 0 and all(m.passive for m in self.models)

    @property
    def mostly_foldy(self):
        return self.n > 0 and self.avg_fold_to_bet > 0.6

    @property
    def any_bluffy(self):
        return any(m.bluffy for m in self.models)

    @property
    def all_station(self):
        return self.n > 0 and all(m.station for m in self.models)


def _avg(xs, default):
    return sum(xs) / len(xs) if xs else default
