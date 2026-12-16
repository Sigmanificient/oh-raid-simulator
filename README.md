# oh-raid-simulator

Event-driven combat simulator for Overgeared Hero Clan Raid builds. Stdlib-only Python 3.11+.

Status: partly validated. The burn damage formula reproduces the game's numbers, and attack rates are
measured from recordings. Kill times of the 8 to 11 s Deep Cavern fights are reproduced within one standard
deviation or so. The 15 s boss fights, **including the Clan Raid, are overshot by about 2.6x** (17.0B simulated
against 6.50B observed), so raid totals from this tool are not usable yet. Read `docs/UNKNOWNS.md` first.
There is no optimizer.

## Simulate a fight from a profile

```sh
nix run . -- simulate profiles/sigma.toml                    # 50 runs of a 15 s fight -> sigma-seed0.png
nix run . -- simulate profiles/sigma.toml --runs 200 -o f.png # more runs, chosen path
nix run . -- simulate profiles/sigma.toml --table --trace    # also the table and events of the average run
nix run . -- evaluate profiles/sigma.toml --samples 10000    # damage distribution
nix run . -- check profiles/sigma.toml                       # validate, list what is not modelled
```

`simulate` runs the fight `--runs` times (seeds `--seed` onwards) and writes a figure with three
panels sharing the time axis: cumulative damage (average and min-max band of the runs), burn stacks
(average and band), and, for the run closest to the average, one lane per item showing each hit,
crit, miss, burn infliction and burn proc. `evaluate` gives the full distribution and the
every-roll-fails / every-roll-succeeds outcomes. Dashed lines mark when a condition switches on (player HP below 50%
and 25%, the cooldown speed-ups that follow, enemy HP at 50% or death with `--enemy-hp`).

Without Nix: `pip install -e .` provides the same `oh-raid` command, or use `python -m raid_sim`.

Options:

- The player's HP follows the hero's drain schedule from the game data (Darkan loses HP on a fixed
  schedule); `--fight FILE` replays the `player_hp_curve` of one observation instead.
- `--set KEY=VALUE` overrides a rule in `raid_sim/mechanics.py`, e.g. `--set burn_crit_accumulates=false`
  or `--set spell_rule=round_robin`. This is how candidate mechanics are tested.
- `--enemy-hp N` sets the enemy's max HP: effects that depend on it apply, and the fight ends on death
  unless `--boss` is given. `--duration S` changes the time limit.

Development: `nix develop -c pytest -q` (the Nix build also runs the tests).

## Layout

| Path | Content |
|---|---|
| `raid_sim/game/*.toml` | Game truth: items with shapes and effects, backpack grids, artifacts, hero / pet / aura / blessing ids |
| `profiles/*.toml` | One player's setup (TOML): references into the game data, grades, levels, bag positions, tooltip values |
| `observations/` | Recorded fights: result screens, timelines, per-frame CSV, player HP curve |
| `data/wiki/*.toml` | Reference tables transcribed from the community wiki (222 items, gear, heroes, blessings, pets); not read by the engine, cross-checked by `tests/test_wiki.py`. Digest and disagreements: `docs/wiki-notes.md` |
| `raid_sim/data.py` | Loading and strict validation of game data and profiles |
| `raid_sim/mechanics.py` | Every tunable rule and whether it is observed, inferred, assumed or unknown |
| `raid_sim/compile.py` | Bag validation (cells, overlap, supply), adjacency, flattening |
| `raid_sim/combat.py` | Event loop: integer ms, ordering by (time, phase, sequence) |
| `raid_sim/damage.py`, `status.py` | Hit/crit resolution and roll sources; burn infliction and activation |
| `raid_sim/evaluate.py`, `report.py` | Monte Carlo, exact enumeration with a budget, witnesses; text reports |

## Writing a profile

A profile says what a player has, nothing about how the fight unfolds. See `profiles/sigma.toml`.

```toml
name = "Sigma"
hero = { ref = "darkan", stars = 1 }     # bag supply and the hero's HP drain come from the game data
artifact = "flameheart"                  # equipped
backpack = "warrior_backpack"

bag = """
.. .. .. CL TS .. .. ..
.. .. AS CL TS .. .. ..
.. .. AS LS G1 PF GR ..
IS .. AS LS G2 PF AR ..
IS .. AS LS .. PF .. ..
"""

[stats]                                  # copied from the Stat Details screen
hp = 24.42e6
atk = 3.19e6
crit_rate = 0.40
attack_dmg_increase = 0.03
item_haste = 0.13
burn_dmg_increase = 0.38
burn_inflict_increase = 0.50

[items]
G1 = { ref = "gloves_of_plague", grade = "legendary+2" }
LS = "longsword"
```

- `bag` is the bag as it looks in game: one two-character code per cell, `..` for empty. Codes are free;
  each is described once under `[items]`. The drawing gives position and is checked against the item's
  shape and the backpack's grid.
- Items are directional: their linked cells turn with them, and a drawing cannot show which way a
  straight or single-cell item faces. An item that is turned in game gets `rot = 90`, `180` or `270`
  (degrees clockwise) in its entry; without it the item is taken as upright.
- An item entry is the game item's name, plus its `grade` for gear (which switches its grade effects on).
  Damage, cooldown, accuracy and crit are computed from `[stats]` and the game data; an entry can still
  override one (`damage = ...`) when a tooltip disagrees.
- `[stats]`, `[blessings]`, `[artifacts]` and `pets` are copied from the game's screens. The engine derives
  the rest: item damage from ATK, cooldown speed from Item Haste, the haste blessing and the hero's HP drain.
- `oh-raid check FILE` validates a profile and prints the tooltip values it computed for every item, to
  compare with the game, plus what the engine ignores.
