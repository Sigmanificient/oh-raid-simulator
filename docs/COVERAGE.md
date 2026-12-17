# Coverage map

What the simulator covers, at what confidence, and what is missing. One line per thing; evidence and numbers
are in `docs/UNKNOWNS.md` and in `raid_sim/mechanics.py` (`STATUS`).

| Label | Meaning |
|---|---|
| OK | modelled, and checked against the game (tooltip, float or HUD reading) |
| INFERRED | modelled from indirect evidence; can be wrong |
| FITTED | a number tuned so totals match; not a measurement |
| ASSUMED | modelled with a guess, nothing checks it |
| MISSING | not modelled; has or may have an effect on raid damage |
| N/A | no effect on raid damage, or already inside the Stat Details numbers |

## 1. Bottom line

| Question | State |
|---|---|
| Damage of one burn proc | OK for all 7 players (floats match to 4 digits) |
| Burn stacks inflicted | INFERRED; end-of-fight count matches (Jailer 234 vs 232/236), mid-fight is low (Skyl ~135 vs 172-182 at the burst) |
| Number of ordinary burn procs | measured in chapter fights: 0.26 +- 0.035 per landed hit and per gloves infliction; ring hits not settled |
| Raid total, "tooltip" rules | upper bound only: 1.2x to 2.5x above observed |
| Raid total, "fitted" rules | matches fights where Flame Surge missed; ~3B low when it hit (Skyl, Sigma); SWMG mean 29.7B vs 29.0B |
| Usable to rank builds | only between burn builds of the same shape, and with caution. Not for non-burn builds |

## 2. Combat rules

| Mechanic | State | Note |
|---|---|---|
| Fight length 15.00 s, timer | OK | |
| Enemy HP / enemy attacks | N/A / MISSING | boss HP treated as infinite; the enemy never hits, so Block and damage taken are not simulated |
| Tooltip damage = ATK x (1 + Attack DMG) x item multiple | OK | 7 items of Sigma's bag reproduce |
| Item cooldown, haste from linked gloves | OK | |
| Faster firing from Forbidden Power (missing HP) | FITTED | rms 0.18 s on measured fire times |
| Darkan HP curve (self-drain) | OK | measured, same in six fights; fixed table, not derived from the abilities |
| Gear opening attack at ~0.4 s | OK | Primal Flame and rings, three recordings |
| Accuracy / MISS, Darkan -6% | ASSUMED | points vs relative not checked |
| Weapon crit multiplier = 1 + Crit DMG | ASSUMED | "Weapon Crit DMG Increase" not added |
| How DMG bonuses stack on direct hits | INFERRED | tooltip x (1 + Forbidden Power + low HP + All DMG) x (1 + boss): 0.99x the direct damage read on three chapter fights |
| "+X% DMG at HP <= 50%" on weapon hits | OK | Jailer and JBlazer floats |
| Burn per stack = 0.1 x ATK x (1 + bonuses) x (1 + boss DMG) | OK | nine tooltips within 0.04%, floats |
| Burn crit = x(1 + Crit DMG) | OK | |
| Burn crit chance starts at Crit Rate, +3% per proc | INFERRED | ramp observed, exact start inferred |
| Burn Inflict Increase applies to gloves only | INFERRED | float values +3 vs +4.5 / +1.5 |
| Burn proc chance per landed hit (tooltip 50%) | **not confirmed** | result rows suggest 0.2-0.3; fitted set uses 0.4 |
| Gloves infliction procs burn | INFERRED that it does, rate unknown | fitted set uses 5% |
| Ring on-hit infliction rolls its own proc | MISSING rule | off by default, on in the fitted set |
| Burn stacks never consumed | INFERRED | counter never decreases |
| Periodic burn tick | MISSING | none seen; `burn_tick_ms` unset |
| Spells (Fireball, Fire Bolt, Training Staff cast) | MISSING | not cast until a rule is chosen |
| Weapon-hit scope of support items = linked slots | INFERRED | |

## 3. Primal Flame and Flameheart

| Thing | State | Note |
|---|---|---|
| Basic attack, burn 1.5 per hit | OK | |
| Burn DMG +35%, burn crit rate ramp | OK | |
| Flame Surge = 9 guaranteed procs when it lands | OK | Skyl recording |
| Flame Surge can miss | INFERRED | explains 10.21B vs 4.62B on the same bag |
| Surge cooldown 8 s, not hasted, damage ~1.5 s after | INFERRED / FITTED | one cast per fight at 9.0-9.6 s |
| Surge can crit as a hit | ASSUMED | |
| The surge's nine burn procs are crits | OK | chapter fights without the Archmage's Ring |
| Mythic: burn crit deals damage twice | INFERRED | SWMG only |
| Flameheart: basic burn +3 | OK | screenshot |
| Flameheart 4 stars: surge interval -2 s (6 s) | OK | artifact screen; matches SWMG's two bursts |
| Flameheart other stars (1-10) | N/A | All DMG Reduction only, 28% to 55% |
| Flameheart DMG Reduction, ownership ATK +4% | N/A | |
| Grade and merge level scaling of Primal Flame | INFERRED | from one level table |

## 4. Items (67 registered)

Shapes, slots, cooldown, damage and accuracy are registered for all. Effects:

| State | Items |
|---|---|
| All effects modelled (4) | Primal Flame, Garnet Ring, Training Staff (its spell cast does nothing, see section 2), Dragon |
| Modelled on assumptions (3) | Longsword (own damage +0.1 x ATK on 50% of hits, kept), Spear and Assault Spear (own haste +6% / +10% per hit, adds up; Block removal ignored) |
| Partly (5) | Archmage's Ring (mythic burn crit DMG off), Gloves of Plague (mythic enemy-HP effect off), Infernal Shield (block ramp and mythic off), Mighty Warrior's Ring (crit DMG ramp and mythic off), Lightning Gloves (HP haste and mythic off) |
| No effects to model (7) | Club, Training Sword, Throwing Axe, Fireball, Fire Bolt, Pile of Coins, Reroll Sale Card |
| Stats only, every effect off (48) | everything else, including Torch (ignite), Celestial Shield, Blood Frenzy, Miracle Sword, Hero's Longsword, Blood Demon Sword, all armor, potions and tools |

Consequences: any build leaning on the 48
"stats only" items is not comparable to a burn build.

## 5. Heroes, aura, pets, artifacts, blessings

| Thing | State | Note |
|---|---|---|
| Darkan: Forbidden Power, HP curve, accuracy -6% | FITTED / OK / ASSUMED | |
| Darkan exclusive items (Blood Demon Sword / Stone) | MISSING | effects off |
| Rebecca: +10% of Block as weapon damage | MISSING | Block is not tracked |
| Other heroes | not registered | |
| Auras (Star's Blessing, Judicator's Blade) | N/A | ownership only, inside Stat Details |
| Pets | N/A | no active skill in the raid; ownership inside Stat Details |
| Artifact ownership bonuses | N/A | inside Stat Details |
| Equipped artifact other than Flameheart | MISSING | only four others can be equipped (Skyshard, Lifespring, Belladonna's Tear, Spine of Hatred), each tied to a gear weapon that is not registered; texts recorded in `artifacts.toml`. The rest are ownership-only |
| Blessing "DMG at HP <= 50%" | OK | burn and weapons |
| Blessing "Forbidden Power max" | FITTED | |
| Other blessing kinds | N/A | inside Stat Details |

## 6. Inputs per player

| Player | Stat Details | Bag | Fights | Weak points |
|---|---|---|---|---|
| Sigma | read | read | 2 (13.53B, 6.50B) + Deep Cavern | none |
| Skyl | read | read | 2, with floats | none |
| JBlazer | read | read | 2 | none |
| Basil | read | read | 2 | |
| Jailer | partial | read | 2 | both fights at "miss" level, unexplained; no Stat Details |
| SWMG | read | read | 2 | none (burst floats decode to whole stacks matching the HUD) |
| Rebecca (Sigma) | read | read | 0 | not validated at all |

## 7. Tooling

| Thing | State |
|---|---|
| Engine, CLI, plot | tested (50 unit tests) |
| Web page, API, SQLite profiles | tested in headless Chrome; not on a real phone |
| Sprites | 55 of 64 items, all pets, 2 heroes, 2 auras; no artifact icons, no gear sprites except Primal Flame's small icon |
| systemd unit, nginx config, NixOS module | written, not tested on a host by me |
| Float / HUD reading scripts | exist only as scratch files, not in the repo |
| Optimizer | not started, on purpose (validation first) |

## 8. What would move the most

1. The proc rule: read Primal Flame's damage row against its hit count in more fights, and count ordinary burn floats between bursts.
2. Stat Details from Jailer.
