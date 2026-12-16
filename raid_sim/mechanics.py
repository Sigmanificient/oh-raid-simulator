"""Tunable game rules. Defaults are assumptions unless STATUS says otherwise; evidence in docs/UNKNOWNS.md."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Mechanics:
    crit_multiplier: float | None = None    # weapon crits; None: 1 + the profile's Crit DMG
    burn_crit_multiplier: float = 2.0
    direct_multiplier: float = 1.0
    first_attack_fraction: float = 1.0
    first_skill_fraction: float = 1.0
    end_inclusive: bool = False
    skill_uses_accuracy: bool = True
    skill_can_crit: bool = True
    weapon_hit_scope: str = "linked"        # "all" | "linked": which weapons an item's weapon effects act on
    spells_count_as_weapon_hits: bool = False
    spell_rule: str = "none"                # "none" | "all" | "round_robin"
    debuff_inflict_multiplier: float | None = None  # on "inflict N debuffs" effects. None: 1 + the profile's Burn Inflict Increase
    debuff_infliction_procs_burn: bool = True       # such an infliction counts as a hit for the burn proc
    burn_damage_per_stack: float | None = None      # None: burn_base_per_atk x the profile's ATK
    burn_base_per_atk: float = 0.1072               # burn damage per stack before bonuses, as a share of ATK
    forbidden_power_from_first_loss: bool = True    # Forbidden Power counts missing HP only from the first HP loss
    hero_accuracy: str = "points"           # "points": hero accuracy change added to item accuracy | "relative" | "off"
    burn_crit_accumulates: bool = True              # "+3% Burn Crit Rate when dealing burn DMG" adds up per proc
    burn_tick_ms: int | None = None
    burn_activation_consumes: bool = False
    activate_burn_rolls: bool = False       # "Activate Burn N times": N rolls of the proc chance instead of N guaranteed procs
    burn_proc_chance: float = 0.5           # chance that a landed hit makes the burning enemy take burn damage
    burn_reaction_includes_self: bool = False
    common_debuff_requires_existing: bool = True


STATUS: dict[str, str] = {
    "crit_multiplier": "assumption: 1 + stat sheet 'Crit DMG' (x2 at 100%), unverified for weapon hits; 'Weapon Crit DMG Increase' is not added",
    "burn_crit_multiplier": "observed x2 at Crit DMG 100% (burn crit floats are exactly twice the normal ones); whether it follows Crit DMG is not known",
    "direct_multiplier": "unknown (stacking of DMG bonuses on displayed damage not established)",
    "first_attack_fraction": "observed 1.0 (first fires at tooltip / 1.13 in six fights: 1.43 s for a 1.6 s item, 2.9 s for 4.1 s)",
    "first_skill_fraction": "unknown",
    "end_inclusive": "unknown",
    "skill_uses_accuracy": "unknown",
    "skill_can_crit": "unknown",
    "weapon_hit_scope": "inferred linked (the item's slots: rings two cells from the gloves show their +10% haste in the bag tooltip, the sword above them does not; gloves activate 1.0-1.5 times/s, not 2.3)",
    "spells_count_as_weapon_hits": "unknown",
    "spell_rule": "unknown (spells are not cast until a rule is chosen)",
    "debuff_inflict_multiplier": "inferred (gloves float +3 = 2 x 1.5; rings and Primal Flame float their unmultiplied 4.5 and 1.5 as +4/+5 and +1/+2)",
    "debuff_infliction_procs_burn": "inferred (gloves have damage rows of 47-52M per activation, close to a weapon's 60-76M per hit; with it rounds 2-4 kill times fit within 0.5 stdev)",
    "burn_damage_per_stack": "observed (nine Burn tooltip readings fit stacks x base x (1 + additive bonuses) within 0.04%)",
    "burn_base_per_atk": "inferred from one profile (base 341.92K fitted on nine tooltip readings, ATK 3.19M)",
    "forbidden_power_from_first_loss": "fitted (fire times: rms 0.18 s with the bonus starting at the first HP loss, 0.38 s counting the 50% opening HP from 0 s)",
    "hero_accuracy": "stated by the hero ability (Darkan: 'Accuracy decreases by 6%'); points or relative, and whether bag tooltips already include it, are not checked",
    "burn_crit_accumulates": "observed rising (Deep Cavern burn floats: 40% crit over the first 5 procs, 85-90% after 10; a constant rate is rejected, p ~ 2e-4); the recording also suggests a ~40% base, which the engine does not add yet",
    "burn_tick_ms": "unknown",
    "activate_burn_rolls": "unknown (a Deep Cavern cast landed about 9 procs at once, raid casts show about 2 to 5)",
    "burn_activation_consumes": "inferred false (raid burn counter never decreases)",
    "burn_proc_chance": "observed (Burn tooltip: 'When hit, 50% chance to take DMG'); which hits count is an assumption (all landed hits)",
    "burn_reaction_includes_self": "unknown",
    "common_debuff_requires_existing": "assumption",
}
