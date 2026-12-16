"""Evaluation over randomness: Monte Carlo, exact enumeration, reachable witnesses."""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass

from .combat import Result, simulate
from .compile import Compiled
from .damage import ScriptedRolls, SeededRolls


@dataclass(frozen=True)
class McStats:
    samples: int
    mean: float
    stderr: float
    stdev: float
    minimum: float      # sampled, NOT a proven bound
    maximum: float      # sampled, NOT a proven bound
    percentiles: dict[int, float]


def monte_carlo(c: Compiled, duration_ms: int, samples: int, seed: int, enemy_hp: float | None = None,
                enemy_dies: bool = True) -> McStats:
    xs = sorted(simulate(c, duration_ms, SeededRolls(seed + k), enemy_hp, None, enemy_dies).total() for k in range(samples))
    mean = statistics.fmean(xs)
    sd = statistics.stdev(xs) if samples > 1 else 0.0
    pct = {p: xs[min(samples - 1, int(p / 100 * samples))] for p in (1, 5, 25, 50, 75, 95, 99)}
    return McStats(samples, mean, sd / math.sqrt(samples), sd, xs[0], xs[-1], pct)


@dataclass(frozen=True)
class Exact:
    leaves: int
    minimum: float
    maximum: float
    mean: float
    min_script: tuple[bool, ...]
    max_script: tuple[bool, ...]


def exact(c: Compiled, duration_ms: int, max_leaves: int = 200_000, enemy_hp: float | None = None,
          enemy_dies: bool = True) -> Exact | None:
    """Enumerate every roll sequence. Returns None when the tree exceeds max_leaves.

    No state merging is done yet, so cost is one simulation per leaf: feasible
    only for a few items or short durations. The extrema are true reachable
    extrema *for the configured mechanics*.
    """
    stack: list[tuple[bool, ...]] = [()]
    leaves = 0
    lo, hi, mean = math.inf, -math.inf, 0.0
    lo_s: tuple[bool, ...] = ()
    hi_s: tuple[bool, ...] = ()
    while stack:
        prefix = stack.pop()
        r = ScriptedRolls(prefix, default=True)
        total = simulate(c, duration_ms, r, enemy_hp, None, enemy_dies).total()
        path = prefix + (True,) * (len(r.probs) - len(prefix))
        prob = math.prod(p if o else 1.0 - p for p, o in zip(r.probs, path))
        leaves += 1
        if leaves > max_leaves:
            return None
        mean += prob * total
        if total < lo:
            lo, lo_s = total, path
        if total > hi:
            hi, hi_s = total, path
        # Siblings: same decisions up to k, the opposite outcome at k.
        stack.extend(path[:k] + (False,) for k in range(len(prefix), len(path)))
    return Exact(leaves, lo, hi, mean, lo_s, hi_s)


def witnesses(c: Compiled, duration_ms: int, enemy_hp: float | None = None,
              enemy_dies: bool = True) -> tuple[Result, Result]:
    """Two reachable outcomes: every roll fails / every roll succeeds.

    They are valid outcomes, not proven extrema: a failed roll can change later
    timing or state in ways that raise total damage.
    """
    return (simulate(c, duration_ms, ScriptedRolls((), default=False), enemy_hp, None, enemy_dies),
            simulate(c, duration_ms, ScriptedRolls((), default=True), enemy_hp, None, enemy_dies))
