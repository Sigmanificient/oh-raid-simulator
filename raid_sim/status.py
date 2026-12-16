"""Burn. Infliction (adding stacks) and activation (dealing damage) are separate operations.

Nothing here is established game behaviour beyond the two verbs existing in
tooltips. Every formula is a parameter of Mechanics; with
burn_damage_per_stack=None activation only counts, it never produces damage.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Burn:
    stacks: float = 0.0
    dmg_bonus: float = 0.0              # additive, from "Burn DMG increases by X%" battle-start effects
    inflicted: list[float] = field(default_factory=list)       # per source
    inflict_events: list[int] = field(default_factory=list)    # per source
    activations: list[int] = field(default_factory=list)       # per source, last slot = periodic tick
    stack_units: list[float] = field(default_factory=list)     # per source: sum of stacks present at each activation
    damage: list[float] = field(default_factory=list)          # per source, only when the formula is set


def new_burn(n_sources: int) -> Burn:
    z = n_sources + 1
    return Burn(inflicted=[0.0] * z, inflict_events=[0] * z, activations=[0] * z, stack_units=[0.0] * z, damage=[0.0] * z)


def inflict(b: Burn, src: int, amount: float, multiplier: float) -> float:
    """Add stacks. Stacks stay fractional internally; the game HUD shows an integer."""
    amt = amount * multiplier
    b.stacks += amt
    b.inflicted[src] += amt
    b.inflict_events[src] += 1
    return amt


def hit_damage(stacks: float, base: float, bonus: float) -> float:
    """Damage of one burn proc. Bonuses add up: stat-sheet Burn DMG Increase, Garnet Ring,
    and the conditional ones. Fitted on tooltip readings, see observations/."""
    return stacks * base * (1.0 + bonus)


def activate(b: Burn, src: int, per_stack: float | None, cond_bonus: float, consumes: bool, mult: float = 1.0) -> float:
    """One activation. Returns damage, or 0.0 when no burn base is known (counts are still recorded)."""
    b.activations[src] += 1
    b.stack_units[src] += b.stacks
    dmg = 0.0
    if per_stack is not None:
        dmg = hit_damage(b.stacks, per_stack, b.dmg_bonus + cond_bonus) * mult
        b.damage[src] += dmg
    if consumes:
        b.stacks = 0.0
    return dmg
