"""Game data (truth, raid_sim/game/*.toml) and profiles (*.oh, one player's setup).

A profile is TOML made of references into the game data, plus the values that
only exist per setup: grades, levels, bag positions, and the damage/cooldown
the bag tooltips display.
"""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, fields, replace
from pathlib import Path
from typing import Any

GAME_DIR = Path(__file__).parent / "game"

TRIGGERS = frozenset({
    "battle_start", "passive", "on_attack", "on_hit", "on_skill_hit",
    "on_weapon_hit", "on_item_inflict_burn", "every",
})
ACTIONS = frozenset({
    "inflict_burn", "activate_burn", "inflict_common_debuff", "activate_spell",
    "weapon_haste", "burn_dmg_bonus", "burn_crit_rate", "hp_for_block", "unsupported",
})
CONDITIONS = frozenset({"", "player_hp_below_half", "enemy_hp_le_half"})
GRADES = ("common", "uncommon", "rare", "epic", "legendary", "mythic")


@dataclass(frozen=True)
class Effect:
    id: str
    action: str
    trigger: str = "passive"
    amount: float = 0.0
    chance: float = 1.0
    times: int = 1
    period_ms: int = 0          # trigger == "every"
    hp_cost: float = 0.0        # action == "hp_for_block"
    condition: str = ""
    grade: str = ""             # lowest gear grade at which the effect is active


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    category: str                                       # "weapon" | "armor" | "spell"
    tags: tuple[str, ...] = ()
    supply: int | None = None                           # None = not seen yet
    shape: tuple[tuple[int, int], ...] | None = None    # None = not seen yet
    effects: tuple[Effect, ...] = ()
    skill: str = ""


@dataclass(frozen=True)
class Artifact:
    target: str | None                      # exclusive item, None for ownership-only artifacts
    add: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class Game:
    items: dict[str, ItemDef]
    backpacks: dict[str, tuple[str, ...] | None]        # grid mask, None = not seen yet
    artifacts: dict[str, Artifact]
    heroes: frozenset[str]
    pets: frozenset[str]
    auras: frozenset[str]
    blessings: dict[str, dict[str, str]]                # kind -> {} or {action, condition}


@dataclass(frozen=True)
class Attack:
    damage: float
    cooldown_ms: int | None     # None: no own cooldown (spells)
    accuracy: float
    crit_chance: float


@dataclass(frozen=True)
class Placed:
    uid: str
    item: ItemDef
    x: int | None
    y: int | None
    rot: int
    attack: Attack | None
    skill_damage: float | None
    skill_cooldown_ms: int | None
    effects: tuple[Effect, ...]     # resolved for this piece's grade and the profile's artifact


@dataclass(frozen=True)
class Profile:
    name: str
    mask: tuple[str, ...] | None
    supply: int
    items: tuple[Placed, ...]
    hp: float | None = None                 # max HP
    burn_base: float | None = None          # burn damage per stack before bonuses
    burn_dmg: float = 0.0                   # Burn DMG Increase (stat sheet)
    burn_inflict: float = 0.0               # Burn Inflict Increase (stat sheet)
    passives: tuple[Effect, ...] = ()       # effects not tied to a bag item (blessings)
    hp_curve: tuple[tuple[int, float], ...] = ()    # (t_ms, hp) the setup inflicts on itself
    haste_curve: tuple[tuple[int, float], ...] = () # (t_ms, speed) applied to every cooldown; () = 1.0
    unapplied: tuple[str, ...] = ()     # referenced elements the engine does not use yet


def _check(raw: dict[str, Any], allowed: set[str], where: str) -> None:
    extra = set(raw) - allowed
    if extra:
        raise ValueError(f"{where}: unknown field(s) {sorted(extra)}")


def _toml(path: Path) -> dict[str, Any]:
    with open(path, "rb") as f:
        return tomllib.load(f)


def _effect(raw: dict[str, Any], where: str) -> Effect:
    _check(raw, {f.name for f in fields(Effect)}, where)
    e = Effect(**raw)
    if e.trigger not in TRIGGERS:
        raise ValueError(f"{where}: unknown trigger {e.trigger!r}")
    if e.action not in ACTIONS:
        raise ValueError(f"{where}: unknown action {e.action!r}")
    if e.condition not in CONDITIONS:
        raise ValueError(f"{where}: unknown condition {e.condition!r}")
    if e.grade and e.grade not in GRADES:
        raise ValueError(f"{where}: unknown grade {e.grade!r}")
    if not 0.0 <= e.chance <= 1.0:
        raise ValueError(f"{where}: chance {e.chance} outside [0, 1]")
    if e.trigger == "every" and e.period_ms <= 0:
        raise ValueError(f"{where}: 'every' needs period_ms > 0")
    return e


def load_game(game_dir: Path = GAME_DIR) -> Game:
    items: dict[str, ItemDef] = {}
    for iid, raw in _toml(game_dir / "items.toml").items():
        where = f"items.toml:{iid}"
        _check(raw, {f.name for f in fields(ItemDef)} - {"id"}, where)
        d = ItemDef(
            id=iid, name=raw["name"], category=raw["category"], tags=tuple(raw.get("tags", ())),
            supply=raw.get("supply"), skill=raw.get("skill", ""),
            shape=tuple((int(a), int(b)) for a, b in raw["shape"]) if "shape" in raw else None,
            effects=tuple(_effect(e, f"{where}:{e.get('id')}") for e in raw.get("effects", ())),
        )
        if d.category not in ("weapon", "armor", "spell"):
            raise ValueError(f"{where}: bad category {d.category!r}")
        items[iid] = d
    artifacts = {}
    for aid, raw in _toml(game_dir / "artifacts.toml").items():
        _check(raw, {"target", "add", "ownership"}, f"artifacts.toml:{aid}")
        add = raw.get("add", {})
        ids = {e.id for e in items[raw["target"]].effects} if "target" in raw else set()
        if set(add) - ids:
            raise ValueError(f"artifacts.toml:{aid}: unknown effect id(s) {sorted(set(add) - ids)}")
        artifacts[aid] = Artifact(raw.get("target"), tuple(add.items()))
    return Game(
        items=items,
        backpacks={k: tuple(v["mask"]) if "mask" in v else None for k, v in _toml(game_dir / "backpacks.toml").items()},
        artifacts=artifacts,
        heroes=frozenset(_toml(game_dir / "heroes.toml")),
        pets=frozenset(_toml(game_dir / "pets.toml")),
        auras=frozenset(_toml(game_dir / "auras.toml")),
        blessings=_toml(game_dir / "blessings.toml"),
    )


def _ref(raw: Any, pool: Any, kind: str, where: str) -> str:
    ref = raw["ref"] if isinstance(raw, dict) else raw
    if ref not in pool:
        raise ValueError(f"{where}: unknown {kind} {ref!r}")
    return ref


def _prob(v: float, where: str) -> float:
    if not 0.0 <= v <= 1.0:
        raise ValueError(f"{where}: probability {v} outside [0, 1]")
    return float(v)


_ENTRY = {"ref", "grade", "level", "at", "rot", "damage", "cooldown", "accuracy", "crit", "skill"}
_TOP = {"name", "hero", "supply", "hp", "hp_curve", "haste_curve", "burn", "aura", "artifact", "artifacts", "pets", "blessings", "backpack", "bag"}


def parse_profile(raw: dict[str, Any], game: Game, where: str = "profile") -> Profile:
    _check(raw, _TOP, where)
    unapplied = []
    for key, pool in (("hero", game.heroes), ("aura", game.auras)):
        if key in raw:
            unapplied.append(f"{key} {_ref(raw[key], pool, key, where)}")
    unapplied += [f"pet {_ref(p, game.pets, 'pet', where)}" for p in raw.get("pets", ())]
    passives = []
    for b in raw.get("blessings", ()):
        kind = game.blessings[_ref(b, game.blessings, "blessing", where)]
        if "action" in kind:
            passives.append(_effect({"id": b["ref"], "amount": b["value"] / 100, **kind}, f"blessings.toml:{b['ref']}"))
        else:
            unapplied.append(f"blessing {b['ref']}")
    unapplied += [f"artifact {_ref(a, game.artifacts, 'artifact', where)} (ownership)" for a in raw.get("artifacts", ())]
    burn = raw.get("burn", {})
    _check(burn, {"base", "dmg_increase", "inflict_increase"}, f"{where}:burn")
    artifact = game.artifacts[_ref(raw["artifact"], game.artifacts, "artifact", where)] if "artifact" in raw else None
    mask = game.backpacks[_ref(raw["backpack"], game.backpacks, "backpack", where)]

    placed: list[Placed] = []
    count: dict[str, int] = {}
    for e in raw["bag"]:
        d = game.items[_ref(e, game.items, "item", where)]
        count[d.id] = count.get(d.id, 0) + 1
        uid = d.id if count[d.id] == 1 else f"{d.id}#{count[d.id]}"
        w = f"{where}:{uid}"
        _check(e, _ENTRY, w)
        rank = -1
        if "grade" in e:
            base = e["grade"].split("+")[0]
            if base not in GRADES:
                raise ValueError(f"{w}: unknown grade {e['grade']!r}")
            rank = GRADES.index(base)
        elif any(x.grade for x in d.effects):
            raise ValueError(f"{w}: {d.id} has grade effects, the entry needs a grade")
        effects = tuple(x for x in d.effects if not x.grade or GRADES.index(x.grade) <= rank)
        if artifact and artifact.target == d.id:
            add = dict(artifact.add)
            effects = tuple(replace(x, amount=x.amount + add.get(x.id, 0.0)) for x in effects)
        attack = None
        if "damage" in e:
            cd = e.get("cooldown")
            if cd is not None and cd <= 0:
                raise ValueError(f"{w}: cooldown must be > 0")
            attack = Attack(float(e["damage"]), None if cd is None else round(cd * 1000),
                            _prob(e["accuracy"], w), _prob(e["crit"], w))
        sk = e.get("skill")
        x, y = e.get("at", (None, None))
        placed.append(Placed(uid, d, x, y, int(e.get("rot", 0)), attack,
                             float(sk["damage"]) if sk else None, round(sk["cooldown"] * 1000) if sk else None, effects))
    return Profile(raw["name"], mask, int(raw["supply"]), tuple(placed), raw.get("hp"), burn.get("base"),
                   burn.get("dmg_increase", 0.0), burn.get("inflict_increase", 0.0), tuple(passives),
                   tuple((round(t * 1000), float(h)) for t, h in raw.get("hp_curve", ())),
                   _haste(raw.get("haste_curve", ()), where), tuple(unapplied))


def _haste(raw: Any, where: str) -> tuple[tuple[int, float], ...]:
    curve = tuple((round(t * 1000), float(m)) for t, m in raw)
    if curve and (curve[0][0] != 0 or any(m <= 0 for _, m in curve) or list(curve) != sorted(curve)):
        raise ValueError(f"{where}:haste_curve must start at t=0, be sorted, and have positive speeds")
    return curve


def load_profile(path: Path, game: Game | None = None) -> Profile:
    return parse_profile(_toml(Path(path)), game or load_game(), str(path))


def load_hp_curve(path: Path) -> tuple[tuple[int, float], ...]:
    """player_hp_curve of an observation file, as (t_ms, hp)."""
    return tuple((round(t * 1000), float(h)) for t, h in _toml(Path(path))["player_hp_curve"])
