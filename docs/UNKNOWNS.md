# Unknown mechanics, evidence, and experiments

Status labels: **observed** (read directly off the game), **inferred** (deduced from observations, can be wrong),
**assumption** (chosen so the code runs), **unknown** (parameterised or unsupported).

The simulator's total is an estimate, not a validated prediction. With the on-hit burn proc from the in-game
Burn tooltip, the default model gives 6.47B mean (stdev 1.55B, p5 3.94B, p95 9.06B) for Sigma's setup against
6.50B observed in the one recorded raid. That agreement is weak evidence:

- one fight cannot discriminate between variants when a single fight varies by +-1.55B;
- the same run ends at ~188 burn stacks against 293 observed. With `burn_inflict_multiplier=1.5` the stacks match
  (281) but the total becomes 9.57B;
- the per-item split does not match: gloves get 0% simulated against 8.7% and 7.8% observed, Training Sword
  13.7% against 1.3%, Primal Flame 38% against 29.7%.

Direct (non-burn) damage is about 4% of the total, so burn rules dominate everything.

## 1. Observed

| Fact | Source |
|---|---|
| Clan Raid lasts 15.00 s of game time; at x2 speed that is ~7.2 s of video | raid video, timer fit slope 2.0 |
| Timer format is seconds:centiseconds | raid HUD shows 04:98, 08:66, 05:72 |
| Attacks can miss ("MISS" floats on both sides) | raid video |
| Burn counter only increases during the fight, ends at 293 | per-frame CSV |
| Pet active skills do not fire in the raid (icons greyed, no Dragon Fire burst) | raid video, player statement |
| Infernal Shield at battle start: HP 24.42M -> 12.21M, Block 8.45M -> 32.88M | HUD, stat sheet |
| Bag tooltip damage and cooldown differ between setups and from the gear screen | Primal Flame 2 s (gear) vs 1.8 s / 1.7 s (bag) |
| Result screen lists damage per item; no "burn" row | raid result tabs |
| "Burn inflicted increases by 3" on Primal Flame basic hits is Flameheart's equip effect (no star needed) | artifact screenshot |
| Burn: "When hit, 50% chance to take 31.66M DMG. DMG increases in proportion to Burn stacks", read at 27 stacks | in-fight Burn tooltip, taken in a different fight from the recorded raid as a reference. The moment (HP above or below 50%) is not recorded |
| Stat sheet percentages are sums of ownership and grade effects: Burn DMG 38% = Primal Flame 35% + Ember Crown 3%; Poison 4%, Spike 4%, Weapon Crit DMG 4%, DMG vs Stunned 3%, Attack DMG 3% each match one artifact | artifact screenshots vs stat sheet |

## 2. Inferred

| Claim | Evidence | Confidence |
|---|---|---|
| "HP <= 50%" on the gloves means the player's HP | the same tooltip says "enemy HP" for its other condition | medium |
| The 50% is measured against HP after the start-of-battle trade (12.21M), not max HP (24.42M) | floating burn numbers go from ~0.8M to ~1.7M per stack around timer 9.81, when HP reaches 6.10M. Read from a low-resolution contact sheet, few samples | low to medium |
| Burn activation does not consume stacks | counter never drops, including after a Flame Surge would have fired at 8 s | medium |
| Burn Inflict Increase (50%) multiplies every infliction | simulated final stacks: 188 +- 21 at x1.0, 282 +- 32 at x1.5 (gloves affecting all weapons), observed 293. Also explains gloves showing 3 per activation (2 x 1.5) in the Dark Hallway report. Contradicted by Primal Flame's 17/11 = 1.55 per activation there | low: one sample, and timing unknowns shift the same number |
| Infernal Shield amounts scale by x1.12 over the tooltip | 12.21 / 10.90 and 24.43 / 21.80; the hero has an "HP +12%" blessing | medium |
| Displayed crit chance is the final one | stat sheet 40% equals every tooltip's 40% | medium |

## 3. Assumptions currently in the code

Each is a field of `Mechanics` in `raid_sim/mechanics.py` (override with `--set`) or a structural choice noted here.

| Assumption | Why it may be wrong | Experiment |
|---|---|---|
| `crit_multiplier = 2.0` | stat sheet says "Crit DMG 100%", plus "Weapon Crit DMG Increase 4%" | record a slow fight with one weapon; compare white vs crit floats for the same item |
| Crit is rolled only after a hit, hit chance = displayed % | "85%" might be something else | count MISS / hits per item over several recordings (binomial check) |
| `first_attack_fraction = 1.0` (first attack after one full cooldown) | raid: first damage at 0.46 s, below the shortest cooldown (1.6 s) | per-frame: read the bag panel, each item flashes when it fires; extract first-fire time per item |
| Bag tooltip cooldowns are final (`apply_haste = False`) | gloves grant +10% Weapon Haste "at start of battle", Assault Spear gains haste on hit | same per-item fire times: measure the real interval per item |
| Triggers resolve immediately, depth-first | game may queue them | only matters once burn damage is modelled; compare order of floats on a frame |
| Reactions to burn infliction are not themselves reacted to | unknown | count "+N" burn floats in the bag panel per source hit |
| "Most common debuff" does nothing when the enemy has no debuff | unknown | watch the first gloves proc before any burn exists |
| Hero, aura, artifact, pets, blessings are already inside tooltip values | the bag tooltip clearly includes some bonuses (values differ from the gear screen), but not necessarily all (e.g. "DMG +80% when HP <= 50%", "Final DMG to Bosses 7%") | unequip one source at a time and re-read the tooltips; compare white floats to tooltip damage |
| Player HP is not simulated; HP-conditional effects follow the `player_hp_curve` of an observation file (`--fight`) | boss attacks, block absorption and evasion are not modelled | needs boss attack pattern; out of scope until damage is validated |
| 4-neighbour adjacency for positional scope | diagonal or explicit slot markers may be the rule | gloves icon shows marked cells: screenshot the highlighted slots for each gloves position |

## 4. Unknown, parameterised

| Parameter | Candidates | What would settle it |
|---|---|---|
| Burn factor (`burn_damage_per_stack`) | taken as 31.66M / 27 = 1.17M per stack from the profile's tooltip reading. Unknown: whether that reading already contained Garnet Ring's +25% or the gloves' +100%, and how it derives from ATK (3.19M) and Burn DMG Increase | the same tooltip at two known moments of one fight (before and after HP <= 50%), with the stack count |
| Which hits can proc burn | all landed hits including skills (current), weapon hits only, per-item rules | burn-coloured floats per frame against item fire times |
| "Activate Burn N times" | N guaranteed procs (current), N rolls at 50% | Flame Surge frame at timer 7.00 |
| Order of the proc relative to the hit's own inflictions | after (current), before | same frames |
| Whether burn damage can crit | not modelled; Archmage's Ring and the locked Primal Flame effect say it can | yellow vs red burn floats |
| How burn damage is attributed in the result screen | to the hitting item (current). Does not explain the two gloves rows (551.6M, 494.7M) nor Training Sword at 84.94M | activation counts on the result screen; a fight with one gloves removed |
| `burn_tick_ms` | off by default: the tooltip describes on-hit damage only | |
| `burn_inflict_multiplier` scope | all inflictions, only some sources | "+N" floats in the bag panel during a fight |
| `weapon_hit_scope` for gloves | all weapons, adjacent weapons, marked slots | move one gloves away from all weapons, compare its debuff row |
| `spell_rule` for Training Staff | all spells, round robin, random, adjacent | Dark Hallway report: staff 3 activations vs fireball icon 2 |
| `haste_model`, and how Item Haste (13%) and Weapon Haste (10%) combine | divide vs reduce, additive vs multiplicative | data so far: rings 4.5 s -> 4.1 s, Primal Flame 2 s -> 1.8 s and 1.7 s in different frames. No single rule fits all three yet |
| `direct_multiplier` | product or sum of DMG bonuses | white floats vs tooltip damage |
| `end_inclusive`, `skill_uses_accuracy`, `skill_can_crit`, `first_skill_fraction` | either | Flame Surge frame at timer 7.00; an attack landing at 0.00 |
| Fractional burn | kept fractional, rounded per infliction, rounded for display only | counter increments of 1 vs 1.5-unit inflictions |

## 5. Not modelled at all

- Assault Spear: remove 3.95M Block, gain 10% haste on hit.
- Longsword: 50% chance to add 329.1K ATK DMG on hit.
- Archmage's Ring: Burn Crit Rate +3% when dealing burn damage (active in the Darkan build). Burn crits in general.
- Poison, Spike, Freeze, Stun.
- Block, evasion, All DMG Reduction, boss attacks.
- Hero skills and skill links (both of Darkan's are locked), Forbidden Power blessing ("Max DMG / Haste +40%").
- Phoenix 2-star effect (extra 1.5 Burn on enhanced weapons): pet effects are taken as inactive in the raid.
- The unexplained 0.18B between the 6.50B total and the per-item rows.
- The jump 5.46B -> 6.00B -> 6.50B at timer 0.44.
- Exact evaluation has no state merging: it enumerates roll sequences and gives up past a budget.

## 6. Material still needed

- The Rebecca / Wizard Backpack screenshots (bag layout, staff tooltip with supply cost, both result tabs). `profiles/rebecca.oh` is built from transcribed text and has no placements.
- For any build: the bag with each gloves selected, so the marked slots are visible.
- A raid recording at x1 speed if the game allows it. At x2 the video has about 19 frames per game second.
- The result screen's activation counts for the raid (the Dark Hallway report had them, the raid screen in the video did not show them).

## 7. Next step

1. More fights. Each recorded raid gives one total, one final burn count and one per-item split; about ten
   would separate the variants above.
2. The 2026-12-16 recording still contains unused data: item fire times in the bag panel, "+N" burn floats per
   item, and coloured damage floats per frame.
