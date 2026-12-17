"""Game data (truth, raid_sim/game/*.toml) and profiles (profiles/*.toml, one player's setup).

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
    "weapon_haste", "burn_dmg_bonus", "burn_crit_rate", "hp_for_block", "haste", "cooldown_add", "unsupported",
    "forbidden_power_cap", "weapon_accuracy", "all_weapon_crit_rate", "burn_crit_twice",
    "self_haste", "self_damage_add",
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
    category: str                                       # "weapon" | "armor" | "tool" | "spell"
    tags: tuple[str, ...] = ()
    supply: int | None = None                           # None = not seen yet
    shape: tuple[tuple[int, int], ...] | None = None    # None = not seen yet
    effects: tuple[Effect, ...] = ()
    damage: float | None = None                         # multiple of ATK
    cooldown: float | None = None                       # seconds before haste; None = no own cooldown
    accuracy: float | None = None
    skill: tuple[str, float, float] | None = None       # (name, damage as a multiple of ATK, cooldown s)
    slots: tuple[tuple[str, tuple[tuple[int, int], ...]], ...] = ()   # (min grade or "", linked cells)


@dataclass(frozen=True)
class Artifact:
    target: str | None                      # exclusive item, None for ownership-only artifacts
    add: tuple[tuple[str, float], ...]
    skill_cooldown: tuple[tuple[int, float], ...] = ()     # (stars needed, the exclusive item's skill cooldown in s)


@dataclass(frozen=True)
class Hero:
    supply: tuple[tuple[int, int], ...]         # (stars, bag supply capacity)
    hp_curve: tuple[tuple[int, float], ...]     # (t_ms, fraction of max HP), () = no self-drain
    # Forbidden Power: weapon DMG and Haste + cap x missing HP fraction; accuracy change in points.
    forbidden_power: float = 0.0
    accuracy: float = 0.0


@dataclass(frozen=True)
class Game:
    items: dict[str, ItemDef]
    backpacks: dict[str, tuple[str, ...] | None]        # grid mask, None = not seen yet
    artifacts: dict[str, Artifact]
    heroes: dict[str, Hero]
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
    uid: str                                    # the profile's two-letter code
    item: ItemDef
    cells: frozenset[tuple[int, int]] | None    # None: not drawn on the bag grid
    slots: frozenset[tuple[int, int]] | None    # absolute linked cells; None: the item has no slots
    attack: Attack | None
    skill_damage: float | None
    skill_cooldown_ms: int | None
    effects: tuple[Effect, ...]     # resolved for this piece's grade and the profile's artifact


@dataclass(frozen=True)
class Profile:
    name: str
    mask: tuple[str, ...] | None
    supply: int | None                      # from the hero's stars; None = no hero given
    items: tuple[Placed, ...]
    hp: float | None = None                 # max HP
    atk: float | None = None
    crit_rate: float = 0.0
    item_haste: float = 0.0
    burn_dmg: float = 0.0                   # Burn DMG Increase
    burn_inflict: float = 0.0               # Burn Inflict Increase
    passives: tuple[Effect, ...] = ()       # effects not tied to a bag item (blessings)
    hp_curve: tuple[tuple[int, float], ...] = ()    # (t_ms, hp), from the hero's self-drain
    forbidden_power: float = 0.0            # cap: hero ability plus blessing
    accuracy: float = 0.0                   # hero accuracy change, in points
    unapplied: tuple[str, ...] = ()         # referenced elements the engine does not use yet
    crit_dmg: float = 1.0                   # stat sheet "Crit DMG": weapon crits deal 1 + this
    boss_dmg: float = 0.0                   # stat sheet "Final DMG dealt to Bosses Increase"
    all_dmg: float = 0.0                    # stat sheet "All DMG Increase" (also part of burn_dmg)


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
            supply=raw.get("supply"), damage=raw.get("damage"), cooldown=raw.get("cooldown"), accuracy=raw.get("accuracy"),
            skill=(raw["skill"]["name"], raw["skill"]["damage"], raw["skill"]["cooldown"]) if "skill" in raw else None,
            slots=tuple((sl.get("grade", ""), tuple((int(a), int(b)) for a, b in sl["cells"])) for sl in raw.get("slots", ())),
            shape=tuple((int(a), int(b)) for a, b in raw["shape"]) if "shape" in raw else None,
            effects=tuple(_effect(e, f"{where}:{e.get('id')}") for e in raw.get("effects", ())),
        )
        if d.category not in ("weapon", "armor", "tool", "spell"):
            raise ValueError(f"{where}: bad category {d.category!r}")
        items[iid] = d
    artifacts = {}
    for aid, raw in _toml(game_dir / "artifacts.toml").items():
        _check(raw, {"target", "add", "ownership", "skill_cooldown"}, f"artifacts.toml:{aid}")
        add = raw.get("add", {})
        ids = {e.id for e in items[raw["target"]].effects} if "target" in raw else set()
        if set(add) - ids:
            raise ValueError(f"artifacts.toml:{aid}: unknown effect id(s) {sorted(set(add) - ids)}")
        artifacts[aid] = Artifact(raw.get("target"), tuple(add.items()),
                                  tuple(sorted((int(k), float(v)) for k, v in raw.get("skill_cooldown", {}).items())))
    return Game(
        items=items,
        backpacks={k: tuple(v["mask"]) if "mask" in v else None for k, v in _toml(game_dir / "backpacks.toml").items()},
        artifacts=artifacts,
        heroes={k: Hero(tuple((int(st), int(n)) for st, n in v.get("supply", {}).items()),
                        tuple((round(t * 1000), float(f)) for t, f in v.get("hp_curve", ())),
                        float(v.get("forbidden_power", {}).get("cap", 0.0)),
                        float(v.get("forbidden_power", {}).get("accuracy", 0.0)))
                for k, v in _toml(game_dir / "heroes.toml").items()},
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


_ENTRY = {"ref", "grade", "level", "rot", "damage", "cooldown", "accuracy", "crit", "skill"}
_TOP = {"name", "hero", "aura", "artifact", "artifacts", "pets", "blessings", "stats", "backpack", "bag", "items"}
_STATS = {"hp", "atk", "crit_rate", "crit_dmg", "attack_dmg_increase", "item_haste", "burn_dmg_increase",
          "burn_inflict_increase", "final_dmg_bosses", "all_dmg_increase"}


def parse_grid(text: str, where: str) -> dict[str, frozenset[tuple[int, int]]]:
    """Bag drawing -> cells per code. One two-character token per cell, '..' for empty."""
    out: dict[str, set[tuple[int, int]]] = {}
    for y, line in enumerate(l for l in text.splitlines() if l.strip()):
        for x, tok in enumerate(line.split()):
            if len(tok) != 2:
                raise ValueError(f"{where}: bag row {y + 1}: {tok!r} is not a two-character code")
            if tok != "..":
                out.setdefault(tok, set()).add((x, y))
    return {k: frozenset(v) for k, v in out.items()}


def _turn(cells: Any, rot: int) -> list[tuple[int, int]]:
    """Rotate cells clockwise as seen on screen (y grows downwards) by rot degrees."""
    out = list(cells)
    for _ in range(rot // 90 % 4):
        out = [(-y, x) for x, y in out]
    return out


def _orient(drawn: frozenset[tuple[int, int]], shape: tuple[tuple[int, int], ...], slots: list[tuple[int, int]],
            rots: tuple[int, ...]) -> frozenset[tuple[int, int]] | None:
    """Absolute slot cells for the first rotation under which the shape covers exactly the drawn cells.

    The drawing fixes where an item is, not which way it faces: a straight item fits at 0 and 180,
    a single cell at every rotation. The first fitting rotation of `rots` wins.
    """
    cx, cy = min(x for x, _ in drawn), min(y for _, y in drawn)
    for rot in rots:
        turned = _turn(shape, rot)
        ox, oy = cx - min(x for x, _ in turned), cy - min(y for _, y in turned)
        if frozenset((x + ox, y + oy) for x, y in turned) == drawn:
            return frozenset((x + ox, y + oy) for x, y in _turn(slots, rot))
    return None


def parse_profile(raw: dict[str, Any], game: Game, where: str = "profile") -> Profile:
    _check(raw, _TOP, where)
    stats = raw.get("stats", {})
    _check(stats, _STATS, f"{where}:stats")
    unapplied = []
    supply = None
    hp_curve: tuple[tuple[int, float], ...] = ()
    fp_cap = accuracy = 0.0
    if "hero" in raw:
        hero = game.heroes[_ref(raw["hero"], game.heroes, "hero", where)]
        stars = raw["hero"]["stars"]
        if stars not in dict(hero.supply):
            raise ValueError(f"{where}: supply of {raw['hero']['ref']} at {stars} star(s) is not in heroes.toml")
        supply = dict(hero.supply)[stars]
        fp_cap, accuracy = hero.forbidden_power, hero.accuracy
        if "hp" in stats:
            hp_curve = tuple((t, f * stats["hp"]) for t, f in hero.hp_curve)
    if "aura" in raw:
        unapplied.append(f"aura {_ref(raw['aura'], game.auras, 'aura', where)}")
    unapplied += [f"pet {_ref(p, game.pets, 'pet', where)}" for p in raw.get("pets", ())]
    unapplied += [f"artifact {_ref(a, game.artifacts, 'artifact', where)} (ownership)" for a in raw.get("artifacts", {})]
    passives = []
    for kind, value in raw.get("blessings", {}).items():
        d = game.blessings[_ref(kind, game.blessings, "blessing", where)]
        if d.get("action") == "forbidden_power_cap":
            if not fp_cap:
                raise ValueError(f"{where}: blessing {kind} needs a hero with Forbidden Power")
            fp_cap += value / 100
        elif "action" in d:
            passives.append(_effect({"id": kind, "amount": value / 100, **d}, f"blessings.toml:{kind}"))
        else:
            unapplied.append(f"blessing {kind}")
    artifact = game.artifacts[_ref(raw["artifact"], game.artifacts, "artifact", where)] if "artifact" in raw else None
    mask = game.backpacks[_ref(raw["backpack"], game.backpacks, "backpack", where)]
    grid = parse_grid(raw.get("bag", ""), where)
    if set(grid) - set(raw["items"]):
        raise ValueError(f"{where}: bag uses code(s) {sorted(set(grid) - set(raw['items']))} missing from [items]")

    placed: list[Placed] = []
    scale = stats["atk"] * (1.0 + stats.get("attack_dmg_increase", 0.0)) if "atk" in stats else None
    for code, e in raw["items"].items():
        w = f"{where}:{code}"
        if isinstance(e, str):
            e = {"ref": e}
        d = game.items[_ref(e, game.items, "item", w)]
        _check(e, _ENTRY, w)
        cells = grid.get(code)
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
        # self_damage_add amounts are multiples of ATK like item damage; without ATK they add nothing.
        effects = tuple(replace(x, amount=x.amount * (scale or 0.0)) if x.action == "self_damage_add" else x for x in effects)

        def dmg(mult: float) -> float:
            if scale is None:
                raise ValueError(f"{w}: computing {d.id}'s damage needs stats.atk (or give the entry a damage)")
            return mult * scale

        # Tooltip values are computed from the game data; an entry may override any of them.
        attack = None
        if "damage" in e or d.damage is not None:
            cd = e.get("cooldown", d.cooldown)
            if cd is not None and "cooldown" not in e:
                cd += sum(x.amount for x in effects if x.action == "cooldown_add")
            if cd is not None and cd <= 0:
                raise ValueError(f"{w}: cooldown must be > 0")
            acc = e.get("accuracy", d.accuracy)
            if acc is None:
                raise ValueError(f"{w}: {d.id} has no accuracy in the game data, give the entry one")
            attack = Attack(float(e["damage"]) if "damage" in e else dmg(d.damage), None if cd is None else round(cd * 1000),
                            _prob(acc, w), _prob(e.get("crit", stats.get("crit_rate", 0.0)), w))
        sk = e.get("skill") or ({"damage": dmg(d.skill[1]), "cooldown": d.skill[2]} if d.skill else None)
        if sk and "skill" not in e and artifact and artifact.target == d.id:
            stars = raw.get("artifacts", {}).get(raw["artifact"], 0)
            for need, cd_s in artifact.skill_cooldown:
                if stars >= need:
                    sk = {**sk, "cooldown": cd_s}
        slots = None
        if cells is not None and d.shape is not None:
            if e.get("rot", 0) % 90:
                raise ValueError(f"{w}: rot must be a multiple of 90")
            rel = [c for g, cs in d.slots if not g or GRADES.index(g) <= rank for c in cs]
            found = _orient(cells, d.shape, rel, (e["rot"],) if "rot" in e else (0, 90, 180, 270))
            if found is None:
                raise ValueError(f"{w}: the cells drawn for {d.id} do not match its shape"
                                 + (f" turned by {e['rot']}" if "rot" in e else f" ({len(d.shape)} cells)"))
            slots = found if d.slots else None
        placed.append(Placed(code, d, cells, slots, attack, float(sk["damage"]) if sk else None,
                             round(sk["cooldown"] * 1000) if sk else None, effects))
    return Profile(raw["name"], mask, supply, tuple(placed), stats.get("hp"), stats.get("atk"),
                   stats.get("crit_rate", 0.0), stats.get("item_haste", 0.0), stats.get("burn_dmg_increase", 0.0) + stats.get("all_dmg_increase", 0.0),
                   stats.get("burn_inflict_increase", 0.0), tuple(passives), hp_curve, fp_cap, accuracy,
                   tuple(unapplied), crit_dmg=stats.get("crit_dmg", 1.0), boss_dmg=stats.get("final_dmg_bosses", 0.0),
                   all_dmg=stats.get("all_dmg_increase", 0.0))


def load_profile(path: Path, game: Game | None = None) -> Profile:
    return parse_profile(_toml(Path(path)), game or load_game(), str(path))


def load_hp_curve(path: Path) -> tuple[tuple[int, float], ...]:
    """player_hp_curve of an observation file, as (t_ms, hp)."""
    return tuple((round(t * 1000), float(h)) for t, h in _toml(Path(path))["player_hp_curve"])
