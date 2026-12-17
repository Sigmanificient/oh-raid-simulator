# Official update notes: what matters for the simulator

Source: https://overgearedhero.com/en/notice/ (all 20 update notes from 0.29.0 to 1.45.0, read 2026-12-17).
Paraphrased; only the lines that bear on raid damage. Nothing in the notes states the Burn proc chance.

| Version | Note | Consequence here |
|---|---|---|
| 1.45.0 (Dec 8) | Fixed: Primal Flame info of a player owning Flameheart 4 stars showed Flame Surge's interval "with its in-battle value" | The in-battle interval differs from the 8 s tooltip only through Flameheart 4 stars. Supports one unhasted cast per 15 s fight for everyone recorded so far (stars 0-2) |
| 1.45.0 | Fixed: spell activation count shown wrong in the battle result details | "Activate" on the result screen is an activation count |
| 1.45.0 | Gear effects shown grey (not applied) or blue (applied) on gear screens; weapon skill window reworked | Tooltip reading only |
| 1.44.0 (Nov 24) | New artifact Flameheart, exclusive to Primal Flame: more Burn inflicted on basic attack hits; from 4 stars the Flame Surge interval is shorter | 6 s cooldown (`artifacts.toml`): the artifact screen says "reduced by 2s"; also seen in Shadow Wizard Money Gang's fights: two bursts, at 7.0-7.9 s and 13.1-14.3 s |
| 1.44.0 | Presets (2 loadouts), Dragon's Blessing presets per hero | Explains "2 Raid" in Skyl's screenshots |
| 1.43.0 (Nov 10) | Artifacts and Showcase added; Showcase tiers raise total HP | HP source not itemised in profiles (stat sheet values are used) |
| 1.43.0 | Damage numbers of gear abilities are drawn above other effects | Why surge floats are readable |
| 1.42.0 (Oct 27) | "DMG Received" tab added to the result screen | Boss damage per boss item is readable after a fight |
| 1.41.0 (Oct 13) | Swapping auras no longer changes Combat Power | Combat Power is not a damage proxy |
| 1.40.0 (Sep 29) | Fixed: the player's damage meter included some effects triggered by enemies; fixed some immediate-damage effects | Result rows before this date are not comparable |
| 1.38.0 (Sep 1) | Gear max level 80 -> 100; hero stars up to 9 | Skyl's Primal Flame 100/100 is the cap |
| 1.34.0 (Jul 7) | Final damage = (Base x Damage Modifier x Critical + Additional Damage) x Final Damage Increase (before: additional damage was added last) | "Final DMG dealt to Bosses" multiplies everything, crits included: matches the boss factor measured on burn floats |
| 1.34.0 | Stat display now includes the Focus (accuracy), Agility (evasion), Haste and Freeze buffs | In-fight stat readings include buffs |
| 1.32.0 (Jun 9) | Fixed: damage miscalculated above a certain threshold; Red Dragon's active intermittently not applied | Older numbers unreliable |
| 1.31.0 (May 21) | Clan Raid added: 2 fights per day, daily season 00:00-23:50 UTC, ranking on accumulated damage | Matches the two fights per day per player |
| 0.30.0 (May 14) | Weapon gear gauge UI improved; damage meter on evasion fixed | The gear weapon shows a skill gauge in fights: a way to time Flame Surge directly |
| 0.29.0 | Damage meter lists an item with 0 damage if it has activations | "Activate" counts activations, not damaging hits |

Not relevant to raids: events, skins and skin skills, Endless Tower, Arena, shop and UI changes, other weapons' balance
(Elderwood Bow, Tracker's Bow, Nature's Ring, Spiral Spear, Bola).
