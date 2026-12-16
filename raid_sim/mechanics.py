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
    weapon_hit_scope: str = "adjacent"      # "all" | "adjacent": which weapons an "On Weapon Hit" item reacts to
    spells_count_as_weapon_hits: bool = False
    spell_rule: str = "none"                # "none" | "all" | "round_robin"
    debuff_inflict_multiplier: float | None = None  # on "inflict N debuffs" effects. None: 1 + the profile's Burn Inflict Increase
    debuff_infliction_procs_burn: bool = True       # such an infliction counts as a hit for the burn proc
    burn_damage_per_stack: float | None = None      # None: burn_base_per_atk x the profile's ATK
    burn_base_per_atk: float = 0.1072               # burn damage per stack before bonuses, as a share of ATK
    low_hp_extra_haste: float = 0.10                # extra speed once HP is at or below a quarter of max
    burn_crit_accumulates: bool = True              # "+3% Burn Crit Rate when dealing burn DMG" adds up per proc
    burn_tick_ms: int | None = None
    burn_activation_consumes: bool = False
    activate_burn_rolls: bool = False       # "Activate Burn N times": N rolls of the proc chance instead of N guaranteed procs
    burn_proc_chance: float = 0.5           # chance that a landed hit makes the burning enemy take burn damage
    burn_reaction_includes_self: bool = False
    common_debuff_requires_existing: bool = True


STATUS: dict[str, str] = {
    "crit_multiplier": "assumption (stat sheet shows 'Crit DMG 100%', reading as x2 is unverified)",
    "direct_multiplier": "unknown (stacking of DMG bonuses on displayed damage not established)",
    "first_attack_fraction": "observed 1.0 (first fires at tooltip / 1.13 in six fights: 1.43 s for a 1.6 s item, 2.9 s for 4.1 s)",
    "first_skill_fraction": "unknown",
    "end_inclusive": "unknown",
    "skill_uses_accuracy": "unknown",
    "skill_can_crit": "unknown",
    "apply_haste": "inferred (bag tooltips include the gloves' weapon haste: 2 s on the gear screen, 1.7-1.8 s in the bag). Other haste comes from the profile's haste_curve",
    "haste_model": "unknown",
    "weapon_hit_scope": "inferred adjacent (gloves activate 1.0-1.5 times/s, matching their 2-3 neighbours, not all 7 weapons; the gloves with one more neighbour activate more in all four rounds)",
    "spells_count_as_weapon_hits": "unknown",
    "spell_rule": "unknown (spells are not cast until a rule is chosen)",
    "debuff_inflict_multiplier": "inferred (gloves float +3 = 2 x 1.5; rings and Primal Flame float their unmultiplied 4.5 and 1.5 as +4/+5 and +1/+2)",
    "debuff_infliction_procs_burn": "inferred (gloves have damage rows of 47-52M per activation, close to a weapon's 60-76M per hit; with it rounds 2-4 kill times fit within 0.5 stdev)",
    "burn_damage_per_stack": "observed (nine Burn tooltip readings fit stacks x base x (1 + additive bonuses) within 0.04%)",
    "burn_base_per_atk": "inferred from one profile (base 341.92K fitted on nine tooltip readings, ATK 3.19M)",
    "low_hp_extra_haste": "measured, cause unknown (cooldowns run a further x1.10 from about 5 s, when HP reaches a quarter)",
    "burn_crit_accumulates": "inferred, low confidence (raid burn floats roughly double late in the fight; flat 3% gives half the observed total)",
    "burn_tick_ms": "unknown",
    "activate_burn_rolls": "unknown (a Deep Cavern cast landed about 9 procs at once, raid casts show about 2 to 5)",
    "burn_activation_consumes": "inferred false (raid burn counter never decreases)",
    "burn_proc_chance": "observed (Burn tooltip: 'When hit, 50% chance to take DMG'); which hits count is an assumption (all landed hits)",
    "burn_reaction_includes_self": "unknown",
    "common_debuff_requires_existing": "assumption",
}
