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

## Web page

A FastAPI server (`raid_sim/server.py`) and a small React page (`web/`) to compose a profile (hero, Stat
Details, bag, gear grades) and run 50 fights. The page shows every fight as a line with the average on top,
the per-item table, and the same detailed figure as `oh-raid simulate`.

```sh
nix run .#default -- --help                 # CLI as before
nix build && ./result/bin/oh-raid-web       # page on http://127.0.0.1:8000 (API docs under /api/docs)
```

Without Nix: `(cd web && npm ci && npm run build) && pip install '.[web]' && oh-raid-web`.
For development, run `oh-raid-web` and `npm run dev` in `web/` (Vite proxies `/api`).

Deployment as a systemd service:

- NixOS: import `nixosModules.default` from this flake and set `services.oh-raid-web.enable = true`
  (`host`, `port`, `assetsDir` are options). It listens on 127.0.0.1:8000; put a reverse proxy in front.
- Other hosts: `deploy/oh-raid-web.service`, with the install steps in its header, and an nginx site in
  `deploy/nginx-raid.1l.is.conf`.
  After the first install, `sh deploy/update.sh` pulls, refreshes the venv (editable install), rebuilds the
  page when `web/` changed, and restarts the service.

Sprites come from the official Fan Kit and are not stored in this repository. Download the kit's `Assets`
folder (Google Drive: "Download all") and unpack it into `OH_ASSETS_DIR` (default `./assets`, in the service
`/var/lib/oh-raid-web/assets`) so that `Assets/03_Item/Warrior/T_Item_Warrior_2Uncommon_Club.png` exists
below it. Items, pets and heroes are matched to files by name (`SPRITE_ALIASES` in `server.py` lists where the
kit spells them differently). The kit has no sprites for gear other than Primal Flame, nor for artifacts and auras;
anything without a sprite is drawn as a coloured tile with its code. The Fan Kit terms ask for the notice
"(c) 5minlab Corp. All rights reserved." wherever fan content is shared, and forbid commercial use: the page
footer carries the notice.

Player profiles are stored in a SQLite file (`OH_DB`, default `./oh-raid.sqlite3`; in the service
`/var/lib/oh-raid-web/profiles.sqlite3`). At start the server imports every `profiles/*.toml` it has never
imported before, so a profile edited or deleted on the page is not overwritten or brought back by a restart.
The page has no login: whoever can reach it can save over or delete any profile, so keep it behind the
reverse proxy's access control if it is exposed.

The page offers two rule sets: the tooltip's 50% burn proc per hit (totals are upper bounds) and the pair
fitted on recorded fights (not a measured rule). See `docs/UNKNOWNS.md`, section 0.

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
