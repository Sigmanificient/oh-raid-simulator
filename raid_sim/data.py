"""Typed build model and JSON loading.

Definitions (game_data/*.json) describe what an item *is*: shape, tags, effects.
Build files describe one concrete setup: placements and the values the game
displayed for that setup. Displayed damage/cooldown vary between setups, so
they never live in the definitions.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, fields, replace
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).parent / "game_data"

TRIGGERS = frozenset({
    "battle_start", "passive", "on_attack", "on_hit", "on_skill_hit",
    "on_weapon_hit", "on_item_inflict_burn", "every",
})
ACTIONS = frozenset({
    "inflict_burn", "activate_burn", "inflict_common_debuff", "activate_spell",
    "weapon_haste", "burn_dmg_bonus", "hp_for_block",
    "unsupported",      # recorded from a tooltip, not modelled; compile() warns when one is active
})
CONDITIONS = frozenset({"", "player_hp_le_50"})


@dataclass(frozen=True)
class Effect:
    id: str
    trigger: str
    action: str
    amount: float = 0.0
    chance: float = 1.0
    times: int = 1
    period_ms: int = 0          # trigger == "every"
    hp_cost: float = 0.0        # action == "hp_for_block"
    condition: str = ""
    locked: bool = False        # locked effects are never applied unless a build unlocks them
    note: str = ""


@dataclass(frozen=True)
class ItemDef:
    id: str
    name: str
    category: str                               # "weapon" | "armor" | "spell"
    tags: tuple[str, ...] = ()
    supply_cost: int | None = None              # None: gear piece (no supply) or unknown, see `supply_unknown`
    supply_unknown: bool = False
    shape: tuple[tuple[int, int], ...] | None = None   # occupied cells at rot 0, None = not known
    effects: tuple[Effect, ...] = ()
    skill_name: str = ""


@dataclass(frozen=True)
class Attack:
    damage: float           # value displayed in the bag tooltip for this setup
    cooldown_ms: int | None  # None: no own cooldown (spells)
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
    effects: tuple[Effect, ...]     # definition effects after lock/unlock/disable resolution


@dataclass(frozen=True)
class Bag:
    name: str
    mask: tuple[str, ...] | None    # rows of '#' (cell) / '.' (hole); None = layout not known
    supply_capacity: int
    supply_used_displayed: int | None
    items: tuple[Placed, ...]


@dataclass(frozen=True)
class Mechanics:
    """Every tunable game rule. Defaults are *assumptions* unless STATUS says otherwise."""
    crit_multiplier: float = 2.0
    direct_multiplier: float = 1.0
    first_attack_fraction: float = 1.0
    first_skill_fraction: float = 1.0
    end_inclusive: bool = False
    skill_uses_accuracy: bool = True
    skill_can_crit: bool = True
    apply_haste: bool = False
    haste_model: str = "divide"             # "divide": cd/(1+h), "reduce": cd*(1-h)
    weapon_hit_scope: str = "all"           # "all" | "adjacent"
    spells_count_as_weapon_hits: bool = False
    spell_rule: str = "none"                # "none" | "all" | "round_robin"
    burn_inflict_multiplier: float = 1.0
    burn_damage_per_stack: float | None = None   # None: burn damage is NOT computed
    burn_tick_ms: int | None = None
    burn_activation_consumes: bool = False
    burn_activate_on_weapon_hit: bool = False
    burn_reaction_includes_self: bool = False
    common_debuff_requires_existing: bool = True
    hp_reference: str = "post_start"        # "post_start" | "max": what "HP <= 50%" is measured against


# status: observed | inferred | assumption | unknown. Details and evidence: docs/UNKNOWNS.md
STATUS: dict[str, str] = {
    "crit_multiplier": "assumption (stat sheet shows 'Crit DMG 100%', reading as x2 is unverified)",
    "direct_multiplier": "unknown (stacking of DMG bonuses on displayed damage not established)",
    "first_attack_fraction": "unknown (raid video shows first damage 0.46 s in, shorter than any cooldown)",
    "first_skill_fraction": "unknown",
    "end_inclusive": "unknown",
    "skill_uses_accuracy": "unknown",
    "skill_can_crit": "unknown",
    "apply_haste": "assumption (bag tooltip cooldowns are taken as already hasted)",
    "haste_model": "unknown",
    "weapon_hit_scope": "unknown (gloves show slot markers, adjacency is likely but unproven)",
    "spells_count_as_weapon_hits": "unknown",
    "spell_rule": "unknown (spells are not cast until a rule is chosen)",
    "burn_inflict_multiplier": "unknown (Burn Inflict Increase 50% exists, its scope is not established)",
    "burn_damage_per_stack": "unknown",
    "burn_tick_ms": "unknown",
    "burn_activation_consumes": "inferred false (raid burn counter never decreases)",
    "burn_activate_on_weapon_hit": "unknown (candidate suggested by raid damage attribution)",
    "burn_reaction_includes_self": "unknown",
    "common_debuff_requires_existing": "assumption",
    "hp_reference": "inferred post_start (burn floats roughly double once HP reaches 6.10M = 50% of 12.21M)",
}


@dataclass(frozen=True)
class Build:
    name: str
    bag: Bag
    mechanics: Mechanics
    hero: dict[str, Any] = field(default_factory=dict)
    aura: dict[str, Any] = field(default_factory=dict)
    artifact: dict[str, Any] = field(default_factory=dict)
    pets: tuple[dict[str, Any], ...] = ()
    blessings: tuple[dict[str, Any], ...] = ()
    stats: dict[str, Any] = field(default_factory=dict)
    # [(t_ms, hp)] taken from a recording. Boss attacks are not simulated, so
    # HP-conditional effects can only follow an observed HP curve.
    scripted_player_hp: tuple[tuple[int, float], ...] = ()
    player_hp: float | None = None
    provenance: str = ""


def _strict(cls: type, raw: dict[str, Any], where: str) -> dict[str, Any]:
    known = {f.name for f in fields(cls)}
    extra = set(raw) - known
    if extra:
        raise ValueError(f"{where}: unknown field(s) {sorted(extra)}")
    return raw


def parse_effect(raw: dict[str, Any], where: str) -> Effect:
    e = Effect(**_strict(Effect, raw, where))
    if e.trigger not in TRIGGERS:
        raise ValueError(f"{where}: unknown trigger {e.trigger!r}")
    if e.action not in ACTIONS:
        raise ValueError(f"{where}: unknown action {e.action!r}")
    if e.condition not in CONDITIONS:
        raise ValueError(f"{where}: unknown condition {e.condition!r}")
    if not 0.0 <= e.chance <= 1.0:
        raise ValueError(f"{where}: chance {e.chance} outside [0, 1]")
    if e.trigger == "every" and e.period_ms <= 0:
        raise ValueError(f"{where}: 'every' needs period_ms > 0")
    return e


def load_item_defs(data_dir: Path = DATA_DIR) -> dict[str, ItemDef]:
    defs: dict[str, ItemDef] = {}
    for fname in ("equipment.json", "bag_items.json"):
        for raw in json.loads((data_dir / fname).read_text())["items"]:
            where = f"{fname}:{raw.get('id')}"
            raw = dict(_strict(ItemDef, raw, where))
            raw["tags"] = tuple(raw.get("tags", ()))
            if raw.get("shape") is not None:
                raw["shape"] = tuple((int(a), int(b)) for a, b in raw["shape"])
            raw["effects"] = tuple(parse_effect(e, f"{where}:{e.get('id')}") for e in raw.get("effects", ()))
            d = ItemDef(**raw)
            if d.category not in ("weapon", "armor", "spell"):
                raise ValueError(f"{where}: bad category {d.category!r}")
            if d.id in defs:
                raise ValueError(f"{where}: duplicate item id")
            defs[d.id] = d
    return defs


def _prob(v: float, where: str) -> float:
    if not 0.0 <= v <= 1.0:
        raise ValueError(f"{where}: probability {v} outside [0, 1]")
    return float(v)


def load_build(path: Path, data_dir: Path = DATA_DIR) -> Build:
    raw = json.loads(Path(path).read_text())
    defs = load_item_defs(data_dir)
    rb = raw["bag"]
    placed: list[Placed] = []
    seen: set[str] = set()
    for ri in rb["items"]:
        uid = ri.get("uid", ri["def"])
        where = f"{path}:{uid}"
        if uid in seen:
            raise ValueError(f"{where}: duplicate uid")
        seen.add(uid)
        if ri["def"] not in defs:
            raise ValueError(f"{where}: unknown item def {ri['def']!r}")
        d = defs[ri["def"]]
        attack = None
        if "attack" in ri:
            a = ri["attack"]
            attack = Attack(float(a["damage"]), a.get("cooldown_ms"),
                            _prob(a["accuracy"], where), _prob(a["crit_chance"], where))
            if attack.cooldown_ms is not None and attack.cooldown_ms <= 0:
                raise ValueError(f"{where}: cooldown must be > 0")
        unlocked = set(ri.get("unlocked_effects", ()))
        disabled = set(ri.get("disabled_effects", ()))
        ids = {e.id for e in d.effects}
        if (unlocked | disabled) - ids:
            raise ValueError(f"{where}: unknown effect id(s) {sorted((unlocked | disabled) - ids)}")
        over = ri.get("effect_overrides", {})   # per-setup tooltip values, e.g. {"basic_burn": {"amount": 4.5}}
        if set(over) - ids:
            raise ValueError(f"{where}: unknown effect id(s) {sorted(set(over) - ids)}")
        effects = tuple(replace(e, **over.get(e.id, {})) for e in d.effects
                        if e.id not in disabled and (not e.locked or e.id in unlocked))
        sk = ri.get("skill")
        placed.append(Placed(uid, d, ri.get("x"), ri.get("y"), int(ri.get("rot", 0)), attack,
                             float(sk["damage"]) if sk else None, int(sk["cooldown_ms"]) if sk else None, effects))
    bag = Bag(rb["name"], tuple(rb["mask"]) if rb.get("mask") else None, int(rb["supply_capacity"]),
              rb.get("supply_used_displayed"), tuple(placed))
    mech = Mechanics(**_strict(Mechanics, raw.get("mechanics", {}), f"{path}:mechanics"))
    return Build(
        name=raw["name"], bag=bag, mechanics=mech, hero=raw.get("hero", {}), aura=raw.get("aura", {}),
        artifact=raw.get("artifact", {}), pets=tuple(raw.get("pets", ())), blessings=tuple(raw.get("blessings", ())),
        stats=raw.get("stats", {}), player_hp=raw.get("player_hp"),
        scripted_player_hp=tuple((int(t), float(h)) for t, h in raw.get("scripted_player_hp", ())),
        provenance=raw.get("provenance", ""),
    )
