# raid_sim

Event-driven combat simulator for Clan Raid builds. Stdlib-only Python 3.11+.

Status: foundation. Timing, hit/crit rolls, burn infliction and source accounting are implemented and tested.
Burn damage, damage-bonus stacking and several triggers are **not established**, so the simulator does not
output a total-damage prediction yet. Read `docs/UNKNOWNS.md` first. There is no optimizer.

```sh
nix develop            # python3 + pytest (nixpkgs#python3, python3Packages.pytest); flake not yet evaluated on a real machine
python -m unittest discover -s tests
python -m raid_sim validate --build raid_sim/game_data/darkan_raid.json
python -m raid_sim simulate --build raid_sim/game_data/darkan_raid.json --duration 15 --seed 42 --trace
python -m raid_sim evaluate --build raid_sim/game_data/darkan_raid.json --samples 10000
python -m raid_sim simulate --build raid_sim/game_data/setup_1.json --set spell_rule='"round_robin"'
python -m raid_sim simulate --build raid_sim/game_data/darkan_raid.json --enemy-hp 5e7     # regular-encounter mode
```

`--set KEY=VALUE` overrides any field of `Mechanics` (JSON value), which is how candidate rules are tested.

## Layout

| File | Role |
|---|---|
| `data.py` | Typed model, JSON loading, strict validation, `Mechanics` and the status of each rule |
| `compile.py` | Bag validation (cells, overlap, supply), adjacency, flattening into `Compiled` |
| `damage.py` | Hit/crit resolution, roll sources (seeded, scripted/replay) |
| `status.py` | Burn: `inflict` and `activate` as separate operations |
| `combat.py` | Event loop: integer ms, ordering by (time, phase, sequence) |
| `evaluate.py` | Monte Carlo, exact enumeration with a budget, reachable witnesses |
| `report.py` | Text reports, always printed with the mechanics in effect and their status |
| `game_data/` | Definitions, two build fixtures, raw observations |

## Conventions

- Definitions hold structure; build files hold the values the game displayed for that setup.
- Observations are stored raw, keyed by what was on screen. Inferred item identity is a separate field with a confidence.
- A probability of exactly 0 or 1 consumes no roll.
- Triggered effects resolve immediately inside the triggering event. Reactions to burn infliction are not reacted to.
- Hero, aura, artifact, pets and blessings are recorded but not applied: displayed tooltip values are assumed to include them.
