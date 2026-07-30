"""CFR (counterfactual regret minimization) — the GTO solver core.

    from cfr import CFRTrainer
    from cfr.kuhn import KuhnPoker
    t = CFRTrainer(KuhnPoker())
    print(t.train(100_000))      # ~ -1/18
    print(t.strategy_table())    # solved equilibrium
"""
from .core import Game, InfoSet, CFRTrainer
from .mccfr import MCCFRTrainer
from .exploitability import exploitability, best_response_value

__all__ = [
    "Game", "InfoSet", "CFRTrainer", "MCCFRTrainer",
    "exploitability", "best_response_value",
]
