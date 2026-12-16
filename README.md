# oh-raid-simulator

Event-driven combat simulator for Overgeared Hero Clan Raid builds. Stdlib-only Python 3.11+.

Status: partly validated. The burn damage formula reproduces the game's numbers, and attack rates are
measured from recordings. Kill times of the 8 to 11 s Deep Cavern fights are reproduced within one standard
deviation. The 15 s boss fights, **including the Clan Raid, are overshot by about 2.3x** (15.1B simulated
against 6.50B observed), so raid totals from this tool are not usable yet. Read `docs/UNKNOWNS.md` first.
There is no optimizer.

## Simulate a fight from a profile

```sh
nix run . -- simulate profiles/sigma.oh                    # one 15 s fight, per-item breakdown
nix run . -- simulate profiles/sigma.oh --seed 42 --trace  # every event
nix run . -- evaluate profiles/sigma.oh --samples 10000    # damage distribution
nix run . -- check profiles/sigma.oh                       # validate, list what is not modelled
```

Without Nix: `pip install -e .` provides the same `oh-raid` command, or use `python -m raid_sim`.

Options:

- The player's HP follows the profile's `hp_curve` (this setup drains its own HP on a fixed schedule);
  `--fight FILE` replays the `player_hp_curve` of one observation instead.
- `--set KEY=VALUE` overrides a rule in `raid_sim/mechanics.py`, e.g. `--set burn_crit_accumulates=false`
  or `--set spell_rule=round_robin`. This is how candidate mechanics are tested.
- `--enemy-hp N` sets the enemy's max HP: effects that depend on it apply, and the fight ends on death
  unless `--boss` is given. `--duration S` changes the time limit.

Development: `nix develop -c pytest -q` (the Nix build also runs the tests).

## Layout

| Path | Content |
|---|---|
| `raid_sim/game/*.toml` | Game truth: items with shapes and effects, backpack grids, artifacts, hero / pet / aura / blessing ids |
| `profiles/*.oh` | One player's setup (TOML): references into the game data, grades, levels, bag positions, tooltip values |
| `observations/` | Recorded fights: result screens, timelines, per-frame CSV, player HP curve |
| `raid_sim/data.py` | Loading and strict validation of game data and profiles |
| `raid_sim/mechanics.py` | Every tunable rule and whether it is observed, inferred, assumed or unknown |
| `raid_sim/compile.py` | Bag validation (cells, overlap, supply), adjacency, flattening |
| `raid_sim/combat.py` | Event loop: integer ms, ordering by (time, phase, sequence) |
| `raid_sim/damage.py`, `status.py` | Hit/crit resolution and roll sources; burn infliction and activation |
| `raid_sim/evaluate.py`, `report.py` | Monte Carlo, exact enumeration with a budget, witnesses; text reports |

## Writing a profile

A profile says what you have, not what it does. Gear effects come from the game data and are switched on
by the piece's `grade`; an `artifact` reference adjusts its target item. What a profile must carry itself
is whatever only exists per setup: bag positions and the damage / cooldown / accuracy / crit the bag
tooltips show, because the formulas producing those numbers are unknown.

Hero, aura, pets and blessings are validated references but not applied yet: their bonuses are assumed to
be inside the tooltip values.
