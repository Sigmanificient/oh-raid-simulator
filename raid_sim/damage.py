"""Accuracy and critical-hit resolution, and the roll sources behind them.

A roll source is any callable (p, tag) -> bool. Probabilities of exactly 0 or 1
consume no roll, so scripted sequences only contain real decisions.
"""
from __future__ import annotations

import random
from typing import Callable

Rolls = Callable[[float, str], bool]


class SeededRolls:
    def __init__(self, seed: int) -> None:
        self._rand = random.Random(seed).random
        self.log: list[bool] = []

    def __call__(self, p: float, tag: str) -> bool:
        if p >= 1.0:
            return True
        if p <= 0.0:
            return False
        out = self._rand() < p
        self.log.append(out)
        return out


class ScriptedRolls:
    """Replays `script`, then answers `default`. Records the probability of every decision taken."""

    def __init__(self, script: tuple[bool, ...] = (), default: bool = True) -> None:
        self.script = script
        self.default = default
        self.probs: list[float] = []

    def __call__(self, p: float, tag: str) -> bool:
        if p >= 1.0:
            return True
        if p <= 0.0:
            return False
        i = len(self.probs)
        self.probs.append(p)
        return self.script[i] if i < len(self.script) else self.default


def resolve_hit(base: float, accuracy: float, crit_chance: float, crit_multiplier: float,
                multiplier: float, rolls: Rolls, tag: str, can_crit: bool = True) -> tuple[bool, bool, float]:
    """Return (hit, crit, damage). Crit is rolled only after a hit (assumption, see UNKNOWNS.md)."""
    if not rolls(accuracy, tag + ":hit"):
        return False, False, 0.0
    crit = can_crit and rolls(crit_chance, tag + ":crit")
    return True, crit, base * multiplier * (crit_multiplier if crit else 1.0)


def expected_hit(base: float, accuracy: float, crit_chance: float, crit_multiplier: float = 2.0) -> float:
    return base * accuracy * (1.0 + crit_chance * (crit_multiplier - 1.0))
