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
    burn_inflict_multiplier: float = 1.0
    burn_damage_per_stack: float | None = None   # None: burn damage is NOT computed
    burn_tick_ms: int | None = None
    burn_activation_consumes: bool = False
    burn_activate_on_weapon_hit: bool = False
    burn_reaction_includes_self: bool = False
    common_debuff_requires_existing: bool = True
    hp_reference: str = "post_start"        # "post_start" | "max": what "HP <= 50%" is measured against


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
    "burn_inflict_multiplier": "unknown (Burn Inflict Increase 50% exists, its scope is not established)",
    "burn_damage_per_stack": "unknown",
    "burn_tick_ms": "unknown",
    "burn_activation_consumes": "inferred false (raid burn counter never decreases)",
    "burn_activate_on_weapon_hit": "unknown (candidate suggested by raid damage attribution)",
    "burn_reaction_includes_self": "unknown",
    "common_debuff_requires_existing": "assumption",
    "hp_reference": "inferred post_start (burn floats roughly double once HP reaches 6.10M = 50% of 12.21M)",
}
