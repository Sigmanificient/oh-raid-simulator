"""Tunable game rules. Defaults are assumptions unless STATUS says otherwise; evidence in docs/UNKNOWNS.md."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Mechanics:
    crit_multiplier: float | None = None    # weapon crits; None: 1 + the profile's Crit DMG
    burn_crit_multiplier: float | None = None      # None: 1 + the profile's Crit DMG
    direct_multiplier: float = 1.0
    first_attack_fraction: float = 1.0
    first_skill_fraction: float = 1.0
    end_inclusive: bool = False
    skill_uses_accuracy: bool = True
    skill_cooldown_hasted: bool = False     # haste shortens skill cooldowns like attack cooldowns
    skill_delay_ms: int = 1500              # time from the cooldown's end to the skill's damage
    skill_can_crit: bool = True
    weapon_hit_scope: str = "linked"        # "all" | "linked": which weapons an item's weapon effects act on
    spells_count_as_weapon_hits: bool = False
    spell_rule: str = "none"                # "none" | "all" | "round_robin"
    debuff_inflict_multiplier: float | None = None  # on "inflict N debuffs" effects. None: 1 + the profile's Burn Inflict Increase
    debuff_infliction_procs_burn: bool = True       # such an infliction counts as a hit for the burn proc
    burn_damage_per_stack: float | None = None      # None: burn_base_per_atk x the profile's ATK
    burn_base_per_atk: float = 0.1                  # burn damage per stack before bonuses, as a share of ATK
    boss_bonus_on_burn: bool = True                 # multiply burn damage by 1 + the profile's Final DMG dealt to Bosses
    boss_bonus_on_weapons: bool = True              # the same on weapon hits
    all_dmg_on_weapons: bool = True                 # All DMG Increase adds to the weapon bonuses (Forbidden Power, low HP)
    skill_burn_always_crits: bool = True            # the burn procs of a weapon skill (Flame Surge) are always crits
    burn_crit_from_crit_rate: bool = True           # burn crit chance starts at the profile's Crit Rate instead of 0
    gear_opening_attack_ms: int | None = 400        # gear weapons (Primal Flame, rings) attack once this soon after the start
    hit_infliction_procs_burn: bool = False         # an 'On Hit: inflict Burn' effect rolls a burn proc of its own
    infliction_proc_chance: float | None = None     # proc chance of infliction rolls (gloves, on-hit inflictions). None: burn_proc_chance
    reaction_procs_burn: bool = False               # 'On Item Inflicting Burn: inflict Burn' (Primal Flame) rolls a proc, at infliction_proc_chance
    hit_infliction_proc_chance: float | None = None # the same for 'On Hit: inflict Burn' alone (rings, Primal Flame). None: infliction_proc_chance
    low_hp_dmg_on_weapons: bool = True              # 'DMG +X% when HP is 50% or below' also raises weapon damage, added to Forbidden Power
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
    "burn_crit_multiplier": 'observed 1 + Crit DMG (JBlazer burn floats: crit / normal = 2.289 at Crit DMG 128.95%; Sigma x2.00 at 100%)',
    "direct_multiplier": "unknown (stacking of DMG bonuses on displayed damage not established)",
    "first_attack_fraction": "observed 1.0 (first fires at tooltip / 1.13 in six fights: 1.43 s for a 1.6 s item, 2.9 s for 4.1 s)",
    "first_skill_fraction": "unknown",
    "end_inclusive": "unknown",
    "skill_uses_accuracy": "inferred (same build, same day: the nine-proc burst is there in one fight and absent in the other, 10.21B against 4.62B)",
    "skill_cooldown_hasted": "inferred false (one Flame Surge per 15 s fight, at 9.0-9.6 s, in three recordings with different haste; a hasted 8 s cooldown would cast at 4-7 s and again before the end)",
    "skill_delay_ms": "fitted (Skyl: the burst floats carry 172-182 stacks, which the burn counter reaches at 9.5-10.0 s; the damage counter jumps between 8.9 and 9.8 s)",
    "skill_can_crit": "unknown",
    "weapon_hit_scope": "inferred linked (the item's slots: rings two cells from the gloves show their +10% haste in the bag tooltip, the sword above them does not; gloves activate 1.0-1.5 times/s, not 2.3)",
    "spells_count_as_weapon_hits": "unknown",
    "spell_rule": "unknown (spells are not cast until a rule is chosen)",
    "debuff_inflict_multiplier": "inferred (gloves float +3 = 2 x 1.5; rings and Primal Flame float their unmultiplied 4.5 and 1.5 as +4/+5 and +1/+2)",
    "debuff_infliction_procs_burn": "inferred (gloves have damage rows of 47-52M per activation, close to a weapon's 60-76M per hit; with it rounds 2-4 kill times fit within 0.5 stdev)",
    "burn_damage_per_stack": "observed (nine Burn tooltip readings fit stacks x base x (1 + additive bonuses) within 0.04%)",
    "all_dmg_increase": "observed on burn (stat, not a switch): Sigma 2026-12-17, 857.9K per stack = 341.92K x (1 + 0.38 + 0.25 + 0.80 + 0.08), within 0.04%; whether it also raises weapon hits is not checked, and the engine does not apply it there",
    "burn_base_per_atk": "observed 0.1 with the boss factor (JBlazer floats decode as whole stacks at 912.75K, predicted 911.8K; Sigma's tooltip fit 0.1072 = 0.1 x 1.07)",
    "skill_burn_always_crits": "observed (2026-12-17 chapter fights without the Archmage's Ring: Primal Flame's burn is 1.077B where two surges of nine crits at 20.5 and 49 stacks give 1.073B; three other fights agree within the hits' own procs)",
    "boss_bonus_on_weapons": "inferred with all_dmg_on_weapons (same fights: direct damage of the bag weapons, read from the teal bars, is 0.89x simulated without the two, 0.99x with both; the pair is not separated, and it follows the burn formula's shape)",
    "all_dmg_on_weapons": "inferred, see boss_bonus_on_weapons",
    "boss_bonus_on_burn": "observed (same floats: burn per stack carries 1 + Final DMG dealt to Bosses)",
    "burn_crit_from_crit_rate": "inferred (JBlazer: 4 of the first 11 burn procs crit at Crit Rate 40%, all crit after 10 s; Deep Cavern 40% over the first 5)",
    "gear_opening_attack_ms": "observed (Primal Flame and both rings fire 0.3-0.5 s after the start in three recordings; plain items do not)",
    "hit_infliction_procs_burn": "unknown (rings deal about twice a plain weapon's burn per hit in Deep Cavern; a ring without infliction does not)",
    "reaction_procs_burn": "inferred (raid of 2026-12-19, Flame Surge missed: Primal Flame is credited 2.11B of burn, about 9 procs, for 12 hits and 48 reactions; its hits alone give about 3). Off by default, on in the 'measured' rule set",
    "hit_infliction_proc_chance": "partly observed (Dark Hallway 105, 2026-12-17: each ring row is about 90% burn from 4 activations, 1.2 to 2.1 procs per ring hit; Primal Flame's own hits show less, 0.3 to 0.6; one number for both is a simplification)",
    "infliction_proc_chance": "unknown (0.15 with burn_proc_chance 0.3 fits raid totals; fitted, not measured)",
    "low_hp_dmg_on_weapons": "observed (weapon floats of Jailer and JBlazer carry the +80% next to Forbidden Power)",
    "forbidden_power_from_first_loss": "fitted (fire times: rms 0.18 s with the bonus starting at the first HP loss, 0.38 s counting the 50% opening HP from 0 s)",
    "hero_accuracy": "stated by the hero ability (Darkan: 'Accuracy decreases by 6%'); points or relative, and whether bag tooltips already include it, are not checked",
    "burn_crit_accumulates": 'observed rising (Deep Cavern burn floats: 40% crit over the first 5 procs, 85-90% after 10; a constant rate is rejected, p ~ 2e-4)',
    "burn_tick_ms": "unknown",
    "activate_burn_rolls": "observed guaranteed (Skyl 2026-12-17 fight 1: nine burn crit floats of 295-313M within 0.6 s, +3.5B on the counter; earlier 3-6 counts merged identical floats)",
    "burn_activation_consumes": "inferred false (raid burn counter never decreases)",
    "burn_proc_chance": "measured lower than the tooltip default kept here: 0.26 +- 0.035 per landed hit by a plain weapon (chapter fights of 2026-12-17, direct/burn bars of the result screen, 55 procs for 214 hits); 0.37 +- 0.13 per Gloves of Plague infliction on one fight",
    "burn_reaction_includes_self": "unknown",
    "common_debuff_requires_existing": "assumption",
}
