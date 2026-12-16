# Notes from the community wiki

Source: the Overgeared Hero Fandom wiki (https://overgearedhero.fandom.com), pages Items, Gear, Stats and
Effects, Enemies, Clan, Darkan, Rebecca, Dragon's Blessing, Pets and Gameplay Overview, read on 2026-12-17.
Wiki content is CC-BY-SA 3.0. The tables are transcribed in `data/wiki/` (items, gear, heroes, blessings,
pets); `tests/test_wiki.py` checks the engine's item data against them.

The wiki is community-written and not always right (several rows repeat another row's recipes, one item
lists itself as its own component). The order of trust used here: in-game reading, then the wiki, then
inference. Every line below is labelled the way `UNKNOWNS.md` labels things.

## 1. Agreement with the engine's data

- **observed (two sources)**: 54 of the 67 registered items are on the wiki's item table, and the 7 gear
  pieces are on its Gear page. Fighter's Helmet, Big Spike, Steel Spike, Lithinum and Lithinum Greatshield are
  not on the wiki. For the 54, the damage multiple, base cooldown and accuracy agree with the in-game
  readings, except the three rows in section 2, and every registered shape has the same number of cells as
  the wiki's footprint.
- **observed**: Primal Flame hits for 1.2x ATK and Flame Surge for 3.0x ATK every 8 s with 9 Burn
  activations, the values the engine uses. The wiki lists its S-rank bonus as Crit Rate +12.5%.
- **observed**: Clan Raid: Sealed Manticore, 15 s limit, 2 attempts a day, ranking on total damage. It cannot
  die, ignores Execute effects, is immune to damage based on HP and does not go berserk. Same text as the
  pre-fight screen in `observations/sealed-manticore.toml`.
- **observed**: Darkan's Forbidden Power (Accuracy -6%, weapon DMG and Haste up to +25% with missing HP) and
  Price of the Pact (every 2 s lose HP, gain it as Block); his hero blessings are Forbidden Power +20/+40%
  and "DMG +25/+40/+80% when HP is below 50%". All three are already in `raid_sim/game/`.

## 2. Where the wiki and the game disagree

| Item | Wiki | In game | Reading |
|---|---|---|---|
| Training Staff cooldown | 3.6 s | 3.3 s tooltip | The tooltip came from a profile with Item Haste 9.91%: 3.6 / 1.0991 = 3.28 shows as 3.3, while 3.6 x (1 - 0.0991) = 3.24 would show as 3.2. Base changed to 3.6 s. This is one more data point for dividing by (1 + haste). **inferred** |
| Torch Burn | 4 | 6 | Both profiles that showed the 6 have Burn Inflict Increase 50%: 4 x 1.5 = 6. **inferred** |
| Dragon Burn | 2 | 3 | Same: 2 x 1.5 = 3. **inferred** |
| Archmage's Ring Burn | 3 | 4.5 in `items.toml` | Same factor. So the bag tooltips (and the amounts copied from them) already include Burn Inflict Increase for these items, which is why the engine applies the profile's multiplier only to the gloves' inflictions. **inferred** |
| Garnet Ring | epic: "ATK DMG +100%" | 3.29M tooltip = 1.0x ATK, the same as Archmage's Ring (no such line) and Training Sword | Taken at the tooltip's 1.0x. Either the ring's base is 0.5x ATK and the wiki line is how it reaches 1.0x, or the wiki is wrong. Not resolved. **unknown** |
| Gladius accuracy | 90% | 85% | From one stash screenshot transcription; to re-read. |
| Greatsword accuracy | 85% | 90% | Same. |
| Archmage's Ring | named "Archwizard's Ring" | Archmage's Ring | Same item. |

## 3. Facts the engine does not use yet

Combat rules (Stats and Effects, Gameplay Overview):

- **observed (wiki)**: critical hits deal 200% by default; Crit DMG raises it separately. The engine uses
  1 + profile Crit DMG for weapons.
- **observed (wiki)**: Burn: when attacked, 50% chance to take 0.1x ATK per stack. Poison: 0.1x ATK per stack
  every 2 s. Spike: when attacked, 50% chance to deal 0.1x ATK per stack. The fitted Burn base is 0.1072x ATK
  per stack, 7% above the wiki's 0.1; the cause is still open (`UNKNOWNS.md`).
- **observed (wiki)**: Swift and Freeze change item speed by 1% per stack; Focus and Dodge add 1% Accuracy or
  evasion per stack, and Dodge cannot bring the attacker's accuracy below 25%. Stun stops cooldowns, Seal
  disables an item. DMG Reduction covers weapon, Burn, Poison and Spike damage, and damage taken cannot go
  below 25%.
- **observed (wiki)**: all damage scales with total ATK. HP scales healing.

Gear (Gear page, all grade lines in `data/wiki/gear.toml`):

- Gear levels belong to the slot and survive swaps; every 10 levels need Blueprints. Upgrade and enhancement
  costs are in the table.
- Mighty Warrior's Ring legendary: "On Hit, all weapon Crit DMG +5%", with no stated cap. Mythic: base cooldown
  -3 s. JBlazer's ring is legendary+3, so the ramp applies to his fights. **unsupported** in the engine.
- Archmage's Ring mythic: Burn Crit DMG increases by twice the Burn Crit Rate. Nobody here has it at mythic.
- Lightning Gloves legendary: linked weapon Haste grows with remaining HP, up to +15% (mythic: +20% more). For
  JBlazer, whose HP drops to 5% by 8 s, this matters mostly in the first seconds. **unsupported**; a linear
  rule in remaining HP would be an assumption.
- Gloves of Plague rare: "Chance to inflict debuff increased by 25%": 50% becomes 75% if additive or 62.5% if
  multiplicative. The engine keeps 50%, the value on the in-game tooltip line. **unknown**
- Infernal Shield legendary: every 5 s, Block Gain +10%. Mythic: while Block is active, all DMG +30%.
- Iron Shield epic: every 4 s, Total ATK +5% (3 times; 5 at legendary, +10% each at mythic).
- Auras: the ownership effect of every owned aura counts. Star's Blessing: Final DMG to Bosses 6%, then
  7/8/10/12/14/17/20% by star. Grace of the Goddess: 10%, then 12% to 30%. Judicator's Blade and Blessing of
  Order only count in PvP.

Heroes and blessings (`data/wiki/heroes.toml`):

- Rebecca: Courage to Protect All adds 10% of current Block to every weapon hit. Her blessings: that skill's DMG
  +10/+20%, Block Gain +10/+15/+30%. Not modelled: the engine does not track Block for Rebecca yet.
- Darkan's base supply ability is 10, Rebecca's 8, +1 per star.
- Dragon's Blessing roll ranges per grade are tabulated; class blessings ([Sword] Weapon DMG and so on) can be
  rolled several times, which is how Sigma's Rebecca reaches 43.35% (18.15 + 25.2).

Pets (`data/wiki/heroes.toml`, pets inactive in the raid as recorded):

- Red Dragon's opener is 40% of the enemy's Max HP, which the Sealed Manticore is immune to, so it is not the
  ~32M seen at 1 s in JBlazer's fights.
- White Wolf Captain: for 10 s all weapons gain 30% Haste and the captain hits 3 times every 3 s. If it did fire
  in the raid it would be a candidate for that early damage, but the raid recordings show greyed pet icons.

Enemy traits (Stats and Effects, Enemies): the full list of resistances, immunities, vulnerabilities and
conditional effects (Weapon Attack Immunity sets weapon hits to 1, Multi-Hit Weakness deals Max-HP damage every
10 hits, Low-HP Invincibility, Non-Crit Seal, and so on). Only the two Sealed Manticore traits matter here.
