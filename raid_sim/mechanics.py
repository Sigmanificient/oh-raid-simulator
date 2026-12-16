"""Tunable game rules. Defaults are assumptions unless STATUS says otherwise; evidence in docs/UNKNOWNS.md."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Mechanics:
    crit_multiplier: float = 2.0
    direct_multiplier: float = 1.0
    first_attack_fraction: float = 1.0
    first_skill_fraction: float = 1.0
    end_inclusive: bool = False
    skill_uses_accuracy: bool = True
    skill_can_crit: bool = True
    apply_haste: bool = False
    haste_model: str = "divide"             # "divide": cd/(1+h), "reduce": cd*(1-h)
    weapon_hit_scope: str = "all"           # "all" | "adjacent"
    spells_count_as_weapon_hits: bool = False
    spell_rule: str = "none"                # "none" | "all" | "round_robin"
    burn_inflict_multiplier: float | None = None    # None: 1 + the profile's Burn Inflict Increase
    burn_damage_per_stack: float | None = None      # None: the profile's burn base
    burn_crit_accumulates: bool = True              # "+3% Burn Crit Rate when dealing burn DMG" adds up per proc
    burn_tick_ms: int | None = None
    burn_activation_consumes: bool = False
    burn_proc_chance: float = 0.5           # chance that a landed hit makes the burning enemy take burn damage
    burn_reaction_includes_self: bool = False
    common_debuff_requires_existing: bool = True


STATUS: dict[str, str] = {
    "crit_multiplier": "assumption (stat sheet shows 'Crit DMG 100%', reading as x2 is unverified)",
    "direct_multiplier": "unknown (stacking of DMG bonuses on displayed damage not established)",
    "first_attack_fraction": "unknown (raid video shows first damage 0.46 s in, shorter than any cooldown)",
    "first_skill_fraction": "unknown",
    "end_inclusive": "unknown",
    "skill_uses_accuracy": "unknown",
    "skill_can_crit": "unknown",
    "apply_haste": "assumption (bag tooltip cooldowns are taken as already hasted)",
    "haste_model": "unknown",
    "weapon_hit_scope": "unknown (gloves show slot markers, adjacency is likely but unproven)",
    "spells_count_as_weapon_hits": "unknown",
    "spell_rule": "unknown (spells are not cast until a rule is chosen)",
    "burn_inflict_multiplier": "inferred (gloves show +3 = 2 x 1.5 in fights; raid ends at 293 stacks vs ~280 simulated)",
    "burn_damage_per_stack": "observed (nine Burn tooltip readings fit stacks x base x (1 + additive bonuses) within 0.04%)",
    "burn_crit_accumulates": "inferred, low confidence (raid burn floats roughly double late in the fight; flat 3% gives half the observed total)",
    "burn_tick_ms": "unknown",
    "burn_activation_consumes": "inferred false (raid burn counter never decreases)",
    "burn_proc_chance": "observed (Burn tooltip: 'When hit, 50% chance to take DMG'); which hits count is an assumption (all landed hits)",
    "burn_reaction_includes_self": "unknown",
    "common_debuff_requires_existing": "assumption",
}
