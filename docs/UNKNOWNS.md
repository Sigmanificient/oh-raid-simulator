# Unknown mechanics, evidence, and experiments

Status labels: **observed** (read directly off the game), **inferred** (deduced from observations, can be wrong),
**assumption** (chosen so the code runs), **unknown** (parameterised or unsupported).

The burn damage formula is validated against the game: nine Burn tooltip readings are reproduced within
0.04% (`tests`), and burn floats in a recorded fight equal stacks x factor exactly, with crits at exactly x2.

Fight totals are **not** validated. Sigma's setup, same bag in every fight, 600 simulated fights each:

| Fight | Observed | Simulated | Burn stacks at the end, observed / simulated at the same time |
|---|---|---|---|
| Deep Cavern R1, 1.25B enemy | killed in 9.34 s | 8.3 s +- 0.9 | 96 / ~176 |
| R2, 2.26B | 7.84 s | 9.3 s +- 1.9 | 114 / ~148 |
| R3, 4.70B | 9.58 s | 13.7 s +- 2.0 | 182 / ~181 |
| R4, 8.03B | 11.38 s | 16.2 s +- 1.4 | 223 / ~215 |
| R5, 18.15B, player died at 14.86 s | 7.67B dealt | 4.84B +- 1.42B | 241 / ~283 |
| Clan Raid, 15 s | 6.50B dealt | 4.82B +- 1.41B | 293 / ~283 |

What this says:

- Burn accrual is about right against enemies without evasion (R3, R4, raid). R1 and R5 show many MISS floats and
  an evasion counter on the enemy; enemy evasion is not modelled.
- Damage is too low late in a fight: big enemies die 4 to 5 s later than observed. In R4 the enemy lost 4.3B
  between 7.6 s and 10.0 s, around a Flame Surge that put six burn floats of 147M to 309M on one frame.
- Result-screen "Activate" counts are higher than simulated hits: rings 4 to 5 against 1.7 simulated in 11.4 s,
  weapons 5 to 7 against 4 to 6, Primal Flame 35 against ~8 hits and casts. So items fire faster than their
  tooltip cooldown, or the counter includes more than hits, or both.
- Gloves of Plague have damage rows in every round (7% to 10% each) and 6 to 16 activations. Under the current
  attribution rule (burn damage goes to the item that hit) they get nothing.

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
| The setup drains its own HP on a fixed schedule: 12.21M after the start trade, then 1.22M steps (5% of max) down to 1.22M at ~8.3 s. Same curve in six fights against different enemies. The result screen counts these under Darkan (7 activations, 8.54M block) | raid and Deep Cavern recordings |
| The ATTACK tab lists all damage: rows sum to the enemy's max HP plus overkill in four rounds | Deep Cavern result screens |
| A burn crit is exactly x2 the non-crit value at the same stack count | round 4 floats: 151.2M and 302.4M at 182 stacks |
| The same bag did 8.03B in 11.4 s (Deep Cavern R4) and 6.50B in 15 s (raid) | recordings |
| Burn: "When hit, 50% chance to take 31.66M DMG. DMG increases in proportion to Burn stacks", read at 27 stacks | in-fight Burn tooltip, taken in a different fight from the recorded raid as a reference. The moment (HP above or below 50%) is not recorded |
| Stat sheet percentages are sums of ownership and grade effects: Burn DMG 38% = Primal Flame 35% + Ember Crown 3%; Poison 4%, Spike 4%, Weapon Crit DMG 4%, DMG vs Stunned 3%, Attack DMG 3% each match one artifact | artifact screenshots vs stat sheet |

## 2. Inferred

| Claim | Evidence | Confidence |
|---|---|---|
| Burn proc damage = stacks x base x (1 + sum of bonuses), bonuses additive: Burn DMG Increase 0.38, Garnet Ring 0.25, blessing 0.80, gloves 1.00; base 341.92K for Sigma | nine tooltip readings at four distinct levels (1.63, 2.43, 2.63, 3.43), all within 0.04% | high |
| The gloves' "HP <= 50%" is the enemy's HP | bonus present with the enemy dead and the player at 67% HP, absent with the enemy near full and the player at 40%. The mythic effect moves the threshold to "enemy HP <= 70%" | high |
| The blessing "DMG +80% when HP is 50% or below" needs HP strictly below half of max HP | absent at 12.21M (exactly half of 24.42M), present at 9.76M | medium (display rounding could hide a hair above half) |
| The +80% blessing adds to burn bonuses instead of multiplying | same fit | high for burn, untested for direct damage |
| base is about 10.7% of ATK (3.19M); ATK x 10% x 1.07 (Final DMG to Bosses 7%) fits within rounding | single profile | low |
| "+3% Burn Crit Rate when dealing burn DMG" (Archmage's Ring) accumulates per proc | flat 3% leaves the raid total 3.9 stdev short; raid burn floats were ~0.8M per stack early and ~1.7M late, a factor 2 | low: one fight |
| Burn activation does not consume stacks | counter never drops, including after a Flame Surge would have fired at 8 s | medium |
| Burn Inflict Increase (50%) multiplies every infliction | "+3" floats on the gloves (2 x 1.5) and "+6", "+9" on torches in the Deep Cavern screenshots; simulated final stacks ~280 at x1.5 against 293 observed (188 at x1.0). Contradicted by Primal Flame's 17/11 = 1.55 per activation in the Dark Hallway report | medium |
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
| How the burn base derives from the profile | fitted per profile (341.92K for Sigma) | the same tooltip readings on a second profile, or after an ATK change |
| Raid boss max HP | believed infinite by the player (the goal is damage, not a kill), so the gloves' +100% is taken as never applying in the raid. Not verified. `--enemy-hp N --boss` tests the alternative. The "13.53B" in the Clan Raid header is the player's raid damage so far that day (the first fight), not boss HP | boss HP bar in a raid recording, if the game shows one |
| Whether "Final DMG dealt to Bosses 7%" applies on top in the raid | not applied | |
| Which hits can proc burn | all landed hits including skills (current), weapon hits only, per-item rules | burn-coloured floats per frame against item fire times |
| "Activate Burn N times" | N guaranteed procs (current), N rolls at 50% | Flame Surge frame at timer 7.00 |
| Order of the proc relative to the hit's own inflictions | after (current), before | same frames |
| Burn crit | modelled: rate starts at 0, Archmage's Ring adds 3% per proc (`burn_crit_accumulates`), crit = x`crit_multiplier`. Unknown: base burn crit rate, cap, whether the tooltip value is pre-crit | crit-marked burn floats per frame in the raid recording |
| How burn damage is attributed in the result screen | to the hitting item (current). Gloves show 47M to 52M per activation in R4 against 60M to 76M for weapons and 140M to 150M for rings, which suggests a gloves activation is itself a "hit" that can proc burn | per-frame: which item animates when a burn float appears |
| What "Activate" counts | hits, hits plus burn procs, or every effect trigger | per-frame item animations in the bag panel against the final count |
| Real attack intervals | tooltip cooldown (current). Activation counts point to shorter intervals, strongly so for the rings | per-frame item animations |
| Flame Surge timing and size | first cast after 8 s, 9 guaranteed procs (current) | the R4 burst frames |
| Enemy evasion | not modelled | MISS counts per round |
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
- The "DMG +80%" blessing on direct (non-burn) damage.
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

The two recordings contain what is needed and have not been mined yet: in the bag panel each item animates
when it fires, "+N" burn floats appear over the inflicting item, and damage floats carry burn and crit marks.
Extracting per-item fire times frame by frame would settle the real attack intervals, the meaning of
"Activate", Flame Surge timing and the gloves' attribution in one pass.
