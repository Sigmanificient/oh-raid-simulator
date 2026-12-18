# Unknown mechanics, evidence, and experiments

Status labels: **observed** (read directly off the game), **inferred** (deduced from observations, can be wrong),
**assumption** (chosen so the code runs), **unknown** (parameterised or unsupported).

The burn damage formula is validated against the game: nine Burn tooltip readings are reproduced within
0.04% (`tests`), and burn floats in a recorded fight equal stacks x factor exactly, with crits at exactly x2.

Fight totals: the 8 to 11 s kills now fit, the 15 s boss fights are overshot by a factor of about 2.3.
Sigma's setup, same bag in every fight, 600 simulated fights each:

| Fight | Observed | Simulated | Burn stacks at the end, observed / simulated |
|---|---|---|---|
| Deep Cavern R1, 1.25B, evasive enemy | killed in 9.34 s | 5.7 s +- 0.6 | 96 / 78 |
| R2, 2.26B | 7.84 s | 6.6 s +- 1.1 | 114 / 103 |
| R3, 4.70B | 9.58 s | 9.0 s +- 1.0 | 182 / 155 |
| R4, 8.03B | 11.38 s | 10.5 s +- 1.0 | 223 / 183 |
| R5, 18.15B final boss, player died at 14.86 s | 7.67B dealt | 21.3B +- 5.0B | 241 / 269 |
| Clan Raid, 15 s | 6.50B dealt | 18.4B +- 3.6B | 293 / 283 |

What closed the earlier gap (the simulator used to be 25% to 40% short):

- Items fire faster than their tooltip cooldown. Measured from the cooldown animation of five items in six
  fights (`observations/2026-12-16-item-fire-times.toml`): 1.13x for the first cycle (Item Haste 13%), about
  1.58x once HP is below half at 1.5 s, about 1.74x after 5 s. Identical in the raid and in Deep Cavern.
- Gloves of Plague act on the weapons in their linked slots (two cells to each side at epic), and their
  activation can itself proc burn.
- The +50% Burn Inflict Increase applies to the gloves' infliction (2 becomes 3), not to rings or Primal Flame.
  The community wiki gives the base amounts (rings 3, Torch 4, Dragon 2, Primal Flame 1): the bag tooltips
  (4.5, 6, 3, 1.5) already include the 50%, so the engine's amounts copied from tooltips must not be
  multiplied again (`docs/wiki-notes.md`).

What is still wrong:

- Long boss fights, and the cause is the number of burn procs, not their size. The raid's per-frame damage
  counter contains about 24 burn-sized steps in 15 s, worth 6.1B of the 6.50B. The default rules produce about
  70 procs: about 30 from weapon hits (61 hits at 50%), about 14 from gloves activations, 27 from three Flame
  Surges. The three surges show in the raid counter as 5.9, 4.4 and 4.4 times the non-crit burn value, which is
  what nine 50% rolls without crit give, not nine guaranteed procs. In Deep Cavern R4 one surge was worth 2.8B
  (about 19 times the non-crit value, with crit-marked floats on screen).
  With `--set debuff_infliction_procs_burn=false --set activate_burn_rolls=true` the raid simulates at
  10.4B +- 2.2B and R5 at 10.5B +- 2.7B, but R2 to R4 then die 0.8 to 2.1 s late. No single rule set fits both modes yet.
- Four players' raid fights (each fight with its own measured HP curve; averages of 200-400 runs; ratio =
  simulated / observed):

  | Rules | Sigma 6.50B | JBlazer 8.41 / 7.32B | Basil 2.65 / 2.98B | Jailer 4.88 / 4.74B |
  |---|---|---|---|---|
  | default | 17.0B (2.6x) | 11.4B (1.45x) | 3.7B (1.31x) | 9.8B (2.0x) |
  | without the "DMG +80% at HP <= 50%" blessing | 11.6B (1.8x) | 7.8B (0.99x) | (no such roll) | 6.8B (1.40x) |
  | `activate_burn_rolls=true` | 14.3B (2.2x) | 8.9B (1.14x) | 3.2B (1.14x) | 8.5B (1.77x) |
  | `debuff_infliction_procs_burn=false` | 12.4B (1.9x) | 9.3B (1.18x) | 3.1B (1.10x) | 6.3B (1.31x) |
  | both of the last two | 9.5B (1.47x) | 6.8B (0.87x) | 2.6B (0.91x) | 5.1B (1.05x) |

  - Jailer's simulated burn stacks match the HUD exactly (234 against 232 and 236), so infliction is counted
    right and the excess is in burn procs. Per item, the simulation gives Primal Flame 3.4B against 1.08-1.24B,
    each Gloves of Plague 1.4-1.5B against 464M (and under 431M in fight 2), Training Sword 1.08B against
    675-712M; Assault Spear and Spear come out low (711M / 532M against 815M / 717M), as expected with their
    on-hit haste not modelled.
  - Turning glove procs off contradicts the result screens, which do give the gloves a damage row (464M for
    Jailer, 1.43B for JBlazer); it fits the totals by removing roughly the right amount, not by being right.
  - Basil's simulated timeline sits inside the p5-p95 band from 6 s to 10 s. JBlazer, Basil and Jailer all show
    damage and burn stacks before any item can fire (Basil: 26M and 5 stacks at 0.48 s); source unknown.
  - The cyan beam around 12-13 s in every recording is the boss (Fiend Shackles: Fiend's Heart attacks at
    12 s; the floats land on the player), not a player skill.
  - Sigma stays furthest off under every rule set, so his profile is the next thing to recheck.
- The boss's listed traits do not explain it: it cannot die and is immune to HP-based damage, with no evasion
  or burn resistance shown (`observations/sealed-manticore.toml`).
- Stacks at kill time are about 20% low in R3 and R4.
- R1's enemy evades about half the hits (observed 16 hits for 30 fires).

## 0. Damage floats (2026-12-17)

Burn floats over the enemy were read frame by frame from the raid recordings (salmon = burn, yellow over
salmon = burn crit, yellow = weapon crit, white = hit) and decoded as whole stacks x a unit.

| Finding | Evidence | Status |
|---|---|---|
| Burn per stack = 0.1 x ATK x (1 + bonuses) x (1 + Final DMG to Bosses) | JBlazer: every float is a whole number of stacks at 912.75K (predicted 911.8K). Sigma: 39 stacks x 830.9K = 32.40M shown | observed |
| Burn crit = x(1 + Crit DMG) | JBlazer 2.289 (Crit DMG 128.95%), Sigma 2.00 (100%) | observed |
| Burn crit chance starts near Crit Rate, then ramps | JBlazer 4 of the first 11 procs crit, all after 10 s; Sigma 1 of 3, then 15 of 18 | inferred |
| Primal Flame and rings attack once 0.3-0.5 s after the start | bag sprites darken in three recordings; explains the ~20 early stacks | observed |
| "+80% DMG at HP <= 50%" also applies to weapon hits | weapon floats of Jailer (14.92M) and JBlazer (18.58M) | observed |
| Flame Surge lands all 9 procs when it hits | Skyl 2026-12-17 fight 1: nine burn crit floats of 295-313M within 0.6 s, +3.5B on the counter. The earlier "3 to 6" merged identical floats | observed |
| One Flame Surge per raid fight, damage at 9.0-9.6 s; the 8 s cooldown is not hasted | same in Sigma's and JBlazer's recordings, whose haste differs; no second burst before 15 s | inferred |
| Flame Surge can miss, and that is most of the fight-to-fight spread | Skyl 2026-12-17, same bag twice: 10.21B with the burst (Primal Flame row 4.04B), 4.62B without it (1.01B) | inferred |
| Per-proc damage is right for every player | float values match stacks x unit to 4 digits (Skyl 2026-12-17: 856.8K per stack at boss 6%, Burn DMG 37%) | observed |

What is still wrong is the **number of ordinary procs**. Simulated means, split by whether Flame Surge hit:

| Player | Observed fights | Defaults (50% per hit, 50% per gloves infliction): hit / miss | Fitted (40% per hit, 5% per infliction): hit / miss |
|---|---|---|---|
| Skyl 12-17 | 10.21B (hit), 4.62B (miss) | 12.0B / 9.5B | 7.5B / 5.1B |
| Sigma | 13.53B, 6.50B (same bag) | 16.1B / 14.2B | 10.4B / 7.3B |
| JBlazer | 8.41B, 7.32B | 11.7B / 9.1B | 8.1B / 5.6B |
| Basil | 2.65B, 2.98B | 4.1B / 3.3B | 3.1B / 2.1B |
| Jailer | 4.88B, 4.74B | 12.1B / 9.4B | 7.5B / 5.2B |
| SWMG (Stat Details read 12-17) | 35.21B, 22.85B (two bursts each) | 37.9B, all fights | 25.6B, all fights (p10-p90 17.0-32.7B) |

- The fitted pair (`burn_proc_chance=0.4`, `infliction_proc_chance=0.05`, `hit_infliction_procs_burn=true`) is
  **fitted, not measured**, and is not the default. It reproduces the fights without the burst; with the
  burst the real fights are 3B above it for both Skyl and Sigma. The real gap between a fight with and
  without the burst is 5.6B (Skyl) and 7.0B (Sigma); the engine's is 2.3-3.2B.
- Gloves do get burn rows (0.39-1.00B each for Skyl), so their inflictions proc sometimes; 50% is far too much.
- Jailer's two fights both sit at the "miss" level (4% chance if misses are independent at 79% accuracy). Not explained.
- The result screen's "Activate" column is recorded in the 2026-12-17 observations; what it counts for
  weapons is not known (Longsword 10 in one fight, 5 in the other).
- SWMG (Mythic Primal Flame, Flameheart 4 stars) was added after the fit: the fitted pair lands on the mean of his
  two fights (29.0B observed, 29.7B simulated). His Burn DMG and boss bonus are inferred, not read off a sheet.
- Until the proc rule is known, raid totals from the default rules are upper bounds, not predictions.

### 0.1 Burn share per item, read from the result bars (2026-12-17)

Each row of the result screen has a two-colour bar: teal for direct damage, purple for burn (the Gloves of Plague
row, an item that never hits, is all purple). That gives, per item, the burn it was credited with.

- Deep Cavern test bag (Primal Flame, Training Sword, Longsword, Club; no gloves or rings), 17.7 s:
  Primal Flame about 1.22B of burn, Longsword about 105M, Club about 39M, Training Sword about 52M (+-10M each).
  With a proc worth 35-50M over that fight, the three plain weapons got about 5 procs from 35 activations
  (roughly 26 landed hits): near 20% per landed hit, not 50%. Primal Flame's share fits two Flame Surges
  (about 0.28B and 0.65B) plus about one proc for every two of its own hits.
- Raid, same day: Training Sword 759.7M and Longsword 686.2M are mostly purple, and one Gloves of Plague row is
  1.12B of pure burn, so procs are credited to items that inflict burn without hitting.
- Second recording, detail view (teal then red bars), two fights: plain weapons 131M of burn from 23 activations
  and 271M from 38. With the stack timeline from the HUD, the three fights pool to about 17 procs for 75-96
  landed hits: 0.17-0.22 per landed hit, up to 0.28 if burn crits were rarer than Crit Rate. Not 0.5.
- Primal Flame's own hits are no different: the enemy HP steps at the Flame Surges (487M; 400M and 692M) account
  for nearly all of its burn (550M; 1.08B). The first reading of the earlier fight ("its hits proc more") was wrong:
  that fight had a second surge.
- Ring test (Dark Hallway 105, both rings, no gloves, two fights of 12 s): each ring row is about 90% burn from
  only 4 activations, 320-460M. With the stack timeline that is at least one proc per ring hit, so inflicting
  burn on hit carries a proc of its own (`hit_infliction_procs_burn`, here near 1.0, not a small chance).
  The plain weapons in the same fights got about 15 procs for 37 activations: 0.4-0.5 per landed hit, twice the
  no-ring figure, for the same weapons and hero. Not explained. Checked and excluded: the per-stack value (the
  same), the burn crit ramp of the Archmage's Ring (counted), a different landing rate (direct damage per
  activation is similar). So 0.22 is not a constant of the game.
- Same stage without the rings (one fight with rows, 20 s): 711M of burn on the four plain weapons for 57
  activations, about 16 procs for about 49 landed hits: 0.33.
- "Activate" on the Attack tab is landed hits for a bag weapon: in four fights the engine's landed hits match
  it (20 s without gloves or rings: 17/13/13/14 against 16.5/12.6/14.2/15.0 simulated; 10.7 s with gloves:
  6/5/6/7 against 7.3/5.9/7.9/7.0). For Primal Flame it is higher than its landed hits (19 against 16, 21 against
  9) and not decoded. For the gloves it equals their inflictions.
- Gloves test (the raid bag without rings, 10.72 s): Debuff Inflict gives 70.5 for Primal Flame (9 hits x 4.5 and
  20 reactions x 1.5), 33 and 27 for the gloves (11 and 9 inflictions of 3). The gloves rows are 304.1M and
  252.8M of pure burn: about 7.5 procs for 20 inflictions, 0.37. Plain weapons in that fight: 6.9 procs for 24 hits.
- Pooled, plain weapons: about 55 procs for 214 landed hits, 0.26 +- 0.035 (by condition 0.18, 0.29, 0.41, 0.29,
  each on 7-17 procs). Gloves inflictions: 0.37 +- 0.13 on one fight. One chance near 0.26-0.30 for hits and
  for gloves inflictions fits all of it; Primal Flame's reactions do not seem to roll (its burn is the surges).
- Rule set "measured": the tooltip's rule at 0.26. On the raid means it gives 0.95-1.17x for five profiles, 1.5x
  for Jailer and 0.84x for SWMG (rms log error 0.19), without any number tuned on raids.
- Replay of the four chapter fights with full rows (`tools/replay_chapters.py`, rule set "measured"):
  landed hits match in three fights (within about one hit per item); in the first Deep Cavern fight the bag
  weapons landed 5/9/9 where the engine gives 11/13/14, not explained. Direct damage of the bag weapons was 0.89x
  the observed teal bars; with All DMG added to the weapon bonuses and the boss bonus multiplying the hit, as in
  the burn formula, it is 0.99x (three fights). Primal Flame's burn fits once the surge procs are crits: 1023M
  against 1077M, 1576M against 1485M; the fight where it stays low (1063M against 1665M) is the one where it
  landed 16 hits against 13.4 simulated. Burn stacks: 60/59, 60/72, 146/130.
- Raid of 2026-12-19, with the detail view and the Weapon DMG / Burn DMG pop-ups (Flame Surge missed). Against
  the fight's own stack timeline: Assault Spear, Club and Training Sword 8.6 procs for 34 hits, 0.25, the chapter
  value again. Rings 2.4 procs for 10 hits: a ring hit is an ordinary hit; "more than one proc per ring hit"
  from the chapter fights was noise on 4 hits. Gloves 5.1 procs for 38 inflictions, 0.13 (0.37 in the one chapter
  fight, on 20). Primal Flame 9 procs for 12 hits and 48 reactions: its reactions roll too, near 0.13.
- Second raid of 2026-12-19 (9.25B, 294 stacks, Flame Surge landed at 9.2 s at about 176 stacks, about 310M a
  tick). The surge is not all credited to Primal Flame on the Attack tab: its row is 3.30B (2.26B without a surge
  in raid 1) while the surge alone is about 2.8B. Both gloves and both rings are 0.25-0.4B above raid 1 and the
  stackless weapons are not, which fits a split by share of stacks inflicted (Primal Flame 41%). Inferred from
  two fights; the engine credits it all to Primal Flame. Does not change totals.
- Burn per ring hit is not constant: 24/5, 21/5, 24/5 and 18/4 over the two raids (4.2 to 4.8); the engine gives 4.5.
- With those rates the engine has the right number of procs per item in that fight and still gives 26% too much
  burn on every row (9.2B against 7.53B): its stacks rise too early (86 at 5 s and 173 at 9 s on average, against
  57/108, 81/174 and 64/160 in the three timed fights; 311 at the end against 213, 271, 284, 293). Per source at
  the end it is only 6-12% high, so the excess is in the first seconds. Open.
- Rule set "best_fit" (was "measured"): 0.22 per landed hit, and 0.15 per infliction fitted on the raid means (rms log error 0.16
  over seven profiles, against 0.20 for "fitted"). Jailer stays 1.4x over and SWMG 0.8x.
- Two Flame Surges 8.8 s apart in a 19.7 s fight: the 8 s cooldown, not hasted, plus the delay.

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
| Bag tooltips are computed values: damage = ATK x (1 + Attack DMG Increase) x item multiple (1.0 Training Sword and rings, 1.2 Primal Flame, 1.5 Club, 1.6 Longsword, 2.1 Assault Spear, 3.0 Flame Surge); cooldown = base / (1 + 10% per linked Gloves of Plague); crit = Crit Rate. All seven items of Sigma's bag match (`tests`) | bag tooltips, stat sheet, gear screen |
| Items are directional: selecting one highlights its linked cells, which turn with the item. Epic Gloves of Plague: two cells to each side. Primal Flame: two cells on each side of the blade and one above the tip. "On <> Weapon/Item" effects act on the linked items | bag screenshots with an item selected |
| The gloves' locked legendary line reads "When enemy HP is below or equal to 50%" on the epic piece | bag tooltip |
| The ATTACK tab lists all damage: rows sum to the enemy's max HP plus overkill in four rounds | Deep Cavern result screens |
| A burn crit is exactly x2 the non-crit value at the same stack count | round 4 floats: 151.2M and 302.4M at 182 stacks |
| The same bag did 8.03B in 11.4 s (Deep Cavern R4) and 6.50B in 15 s (raid) | recordings |
| Burn: "When hit, 50% chance to take 31.66M DMG. DMG increases in proportion to Burn stacks", read at 27 stacks | in-fight Burn tooltip, taken in a different fight from the recorded raid as a reference. The moment (HP above or below 50%) is not recorded |
| Stat sheet percentages are sums of ownership and grade effects: Burn DMG 38% = Primal Flame 35% + Ember Crown 3%; Poison 4%, Spike 4%, Weapon Crit DMG 4%, DMG vs Stunned 3%, Attack DMG 3% each match one artifact | artifact screenshots vs stat sheet |

## 2. Inferred

| Claim | Evidence | Confidence |
|---|---|---|
| Burn proc damage = stacks x base x (1 + sum of bonuses), bonuses additive: Burn DMG Increase 0.38, Garnet Ring 0.25, blessing 0.80, gloves 1.00; base 341.92K for Sigma | nine tooltip readings at four distinct levels (1.63, 2.43, 2.63, 3.43), all within 0.04% | high |
| Stash/bag Burn line (shown on Dragon and Torch) = 0.1 x ATK x (1 + Burn DMG Increase 0.38) = 441.0K; Spike line = 0.1 x ATK x (1 + Spike 0.04) = 332.3K; both give ATK = 3.1957M, which also reproduces 3.29M, 6.58M and 7.57M tooltips | five tooltip values from one stat sheet, each within rounding | medium: ATK is solved from the Burn line itself, so only the other four are independent |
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
| One cooldown speed for every item: (1 + Item Haste) x (1 + 0.65 x missing HP fraction), Forbidden Power with cap 25% (Darkan) + 40% (blessing), counted from the first HP loss at 1.5 s. Fire times of five items in six fights: rms 0.18 s, against 0.31 s for the former fitted two-step curve (x1.40 below half, x1.10 at a quarter), with no fitted factor | ignoring the 50% HP missing at battle start is fitted, not explained (counting it gives 0.38 s); Longsword runs a bit slower than the rest, the shield faster; Assault Spear has its own haste gain; the ability says "weapon Haste" but the shield (armor) follows it too | per-item curves once the detector handles covered sprites |
| Forbidden Power also raises weapon DMG by the same factor (ability text); applied to weapon attacks and Flame Surge, not to burn | skills may not count as "weapon DMG"; burn might | white floats of one weapon early vs late in a fight |
| Darkan's "Accuracy -6%" is applied as -6 points to every item (85% -> 79%) | it could be relative (85% -> 79.9%), or already included in the bag tooltips (they show the items' base accuracy, so probably not) | MISS counts per item over several recordings |
| Item level and tier are not modelled (levels belong to the gear slot and move with swaps, per the community wiki): a profile's `level` is recorded only, and stats come from the stat sheet, so a profile is right only for the levels and tiers it was read at | Primal Flame 1 -> 50 at Tier 5 only added flat ATK (x7.63 into total ATK, multiples unchanged), but other items scale differently with level, and tiers change stats too | per item: gear tooltips at two levels and at two tiers; which numbers move (damage multiple, effect amounts, cooldown) |
| Gloves of Plague debuff chance is 50% (gear effect text) | the community wiki lists a rare grade effect "Chance to inflict debuff increased by 25%", and every gloves seen so far is rare or better; whether the in-game 50% already includes it is not known | the gloves' own tooltip in the bag (Effects by Grade) |
| Lightning Gloves' "Weapon Accuracy increases by 10%" is +10 points on linked weapons; Mighty Warrior's Ring's +5% weapon Crit Rate is on every weapon; their HP-based haste and on-hit Crit DMG ramp are not modelled | wiki text only, no game tooltip read yet | bag tooltips of JBlazer's weapons with and without those items |
| Garnet Ring hits for 1.0x ATK | its bag tooltip (3.29M) equals Archmage's Ring and Training Sword at 1.0x; the wiki's epic line says "Increase ATK DMG by 100%", which would make it 2.0x unless the ring's base is 0.5x | the gear-screen tooltip of a Garnet Ring below epic |
| The 0.46 s damage seen at the start of the raid is not an item attack | no item fires before 1.4 s | find its source frame |
| Triggers resolve immediately, depth-first | game may queue them | only matters once burn damage is modelled; compare order of floats on a frame |
| Reactions to burn infliction are not themselves reacted to | unknown | count "+N" burn floats in the bag panel per source hit |
| "Most common debuff" does nothing when the enemy has no debuff | unknown | watch the first gloves proc before any burn exists |
| Hero, aura, artifact, pets, blessings are already inside tooltip values | the bag tooltip clearly includes some bonuses (values differ from the gear screen), but not necessarily all (e.g. "DMG +80% when HP <= 50%", "Final DMG to Bosses 7%") | unequip one source at a time and re-read the tooltips; compare white floats to tooltip damage |
| Player HP is not simulated; it follows the hero's measured drain curve, or an observation's `player_hp_curve` with `--fight` | boss attacks, block absorption and evasion are not modelled | needs boss attack pattern; out of scope until damage is validated |
| Gloves below epic have one slot on each side | assumed from the epic effect "+2 Slots"; the epic gloves' four slots (two cells each side) are read off the game | a rare gloves selected in the bag |
| Primal Flame's five slots do not depend on its grade | seen at legendary+3 only | the same item at another grade |
| The two gloves activate equally | they link to the same kind of items (spear, longsword, Primal Flame, one ring), yet the legendary one activates about 30% more in all four recorded rounds | unknown |

## 4. Unknown, parameterised

| Parameter | Candidates | What would settle it |
|---|---|---|
| How the burn base derives from the profile | `burn_base_per_atk` = 10.72% of ATK, from one profile (341.92K for ATK 3.19M). With ATK 3.1957M this is 1.070 x (0.1 x ATK): a flat 10% of ATK times an unidentified +7% (Attack DMG 3% + 4% from somewhere?), which the stash Burn line does not show | the same tooltip readings on a second profile, or after an ATK change; which stat sheet entry makes the 7% |
| Hero HP drain | stored per hero as fractions of max HP (`heroes.toml`), measured with Infernal Shield equipped. How it splits between the hero and the shield, and how it scales with stars, is unknown | a fight without the shield |
| Supply by hero stars | only the star levels seen are in `heroes.toml` | hero screens at other star counts |
| Raid boss HP | "This enemy cannot die" (boss trait). Whether it has an HP bar that can pass below half is not shown, so the gloves' +100% is taken as never applying in the raid. `--enemy-hp N --boss` tests the alternative. The "13.53B" in the Clan Raid header is the player's raid damage so far that day (the first fight), not boss HP | boss HP bar in a raid recording, if the game shows one |
| Whether "Final DMG dealt to Bosses 7%" applies on top in the raid | not applied | |
| Which hits can proc burn | all landed hits including skills (current), weapon hits only, per-item rules | burn-coloured floats per frame against item fire times |
| "Activate Burn N times" | N guaranteed procs (current), N rolls at 50% | Flame Surge frame at timer 7.00 |
| Order of the proc relative to the hit's own inflictions | after (current), before | same frames |
| Burn crit | modelled: rate starts at 0, Archmage's Ring adds 3% per proc (`burn_crit_accumulates`), crit = x`crit_multiplier`. Unknown: base burn crit rate, cap, whether the tooltip value is pre-crit | crit-marked burn floats per frame in the raid recording |
| How burn damage is attributed in the result screen | to the hitting item (current). Gloves show 47M to 52M per activation in R4 against 60M to 76M for weapons and 140M to 150M for rings, which suggests a gloves activation is itself a "hit" that can proc burn | per-frame: which item animates when a burn float appears |
| What "Activate" counts | for weapons it equals landed hits (fires x accuracy: 28 of 33 in R3, 22 of 25 in R2). Primal Flame's count (16 to 35) is hits + casts + 9 per cast, plus 5 to 7 unexplained | |
| Flame Surge | cooldown runs on the haste curve (casts near 5.5 s and 10 s); 9 guaranteed procs (seen in R4), yet only about 2 per cast in the raid | burn tooltip and boss traits during a raid |
| Enemy evasion and boss rules | not modelled. Needed for R1, R5 and the raid | MISS counts per fight; whether the raid's Burn tooltip still says 50% |
| `burn_tick_ms` | off by default: the tooltip describes on-hit damage only | |
| `burn_inflict_multiplier` scope | all inflictions, only some sources | "+N" floats in the bag panel during a fight |
| `weapon_hit_scope` for gloves | all weapons, adjacent weapons, marked slots | move one gloves away from all weapons, compare its debuff row |
| `spell_rule` for Training Staff | all spells, round robin, random, adjacent | Dark Hallway report: staff 3 activations vs fireball icon 2 |
| `haste_model`, and how Item Haste (13%) and Weapon Haste (10%) combine | divide vs reduce, additive vs multiplicative | data so far: rings 4.5 s -> 4.1 s, Primal Flame 2 s -> 1.8 s and 1.7 s in different frames, Training Staff 3.6 s (wiki base) -> 3.3 s at Item Haste 9.91% (dividing gives 3.28, reducing 3.24). No single rule fits all yet |
| `direct_multiplier` | product or sum of DMG bonuses | white floats vs tooltip damage |
| `end_inclusive`, `skill_uses_accuracy`, `skill_can_crit`, `first_skill_fraction` | either | Flame Surge frame at timer 7.00; an attack landing at 0.00 |
| Fractional burn | kept fractional, rounded per infliction, rounded for display only | counter increments of 1 vs 1.5-unit inflictions |

## 5. Not modelled at all

- Assault Spear: remove 3.95M Block, gain 10% haste on hit.
- Longsword: 50% chance to add 329.1K ATK DMG on hit.
- The "DMG +80%" blessing on direct (non-burn) damage.
- Poison, Spike, Freeze, Stun.
- Block, evasion, All DMG Reduction, boss attacks.
- Hero skills and skill links (both of Darkan's are locked). Price of the Pact (every 2 s: lose 1.09M HP, gain 1.09M Block) is only present through the measured HP curve.
- Phoenix 2-star effect (extra 1.5 Burn on enhanced weapons): pet effects are taken as inactive in the raid.
- The unexplained 0.18B between the 6.50B total and the per-item rows.
- The jump 5.46B -> 6.00B -> 6.50B at timer 0.44.
- Exact evaluation has no state merging: it enumerates roll sequences and gives up past a budget.

## 6. Material still needed

- The Rebecca / Wizard Backpack screenshots (bag layout, staff tooltip with supply cost, both result tabs). `profiles/rebecca.toml` is built from transcribed text and has no placements.
- For any build: the bag with each gloves selected, so the marked slots are visible.
- A raid recording at x1 speed if the game allows it. At x2 the video has about 19 frames per game second.
- The result screen's activation counts for the raid (the Dark Hallway report had them, the raid screen in the video did not show them).

## 7. Next step

1. Why a raid produces a third of the simulated burn procs. Counting burn-sized steps in the enemy HP of the
   Deep Cavern rounds, the same way as for the raid counter, would show whether the two modes really differ
   or whether the Deep Cavern fit hides compensating errors.
2. Per-item fire times for Primal Flame, Assault Spear and Archmage's Ring (sprites covered by floats).
3. Hit and miss counts per fight, to model enemy evasion.
