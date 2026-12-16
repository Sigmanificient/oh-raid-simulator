"""Resolve a Build into the flat structure the combat loop reads."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .data import Bag, Build, Effect, Mechanics, Placed


@dataclass(frozen=True)
class CItem:
    idx: int
    uid: str
    is_weapon: bool
    is_spell: bool
    damage: float
    cooldown_ms: int | None
    accuracy: float
    crit_chance: float
    skill_damage: float | None
    skill_cooldown_ms: int | None
    by_trigger: dict[str, tuple[Effect, ...]]


@dataclass(frozen=True)
class Compiled:
    name: str
    items: tuple[CItem, ...]
    neighbors: tuple[frozenset[int], ...] | None   # None when placements are unknown
    spells: tuple[int, ...]
    mech: Mechanics
    player_hp: float | None
    scripted_player_hp: tuple[tuple[int, float], ...]
    warnings: tuple[str, ...]


def cells(p: Placed) -> frozenset[tuple[int, int]] | None:
    """Occupied grid cells. Rotation is clockwise in 90 degree steps around the origin cell."""
    if p.x is None or p.y is None or p.item.shape is None:
        return None
    out = set()
    for dx, dy in p.item.shape:
        for _ in range(p.rot // 90 % 4):
            dx, dy = -dy, dx
        out.add((p.x + dx, p.y + dy))
    return frozenset(out)


def validate_bag(bag: Bag) -> list[str]:
    """Return hard errors (overlap, out of grid, supply). Unknown data is reported by compile(), not here."""
    errors: list[str] = []
    occupied: dict[tuple[int, int], str] = {}
    for p in bag.items:
        if p.rot % 90:
            errors.append(f"{p.uid}: rotation {p.rot} is not a multiple of 90")
        cs = cells(p)
        if cs is None:
            continue
        if bag.mask is None:
            errors.append(f"{p.uid}: placed but the bag has no mask")
            continue
        for x, y in sorted(cs):
            if not (0 <= y < len(bag.mask) and 0 <= x < len(bag.mask[y]) and bag.mask[y][x] == "#"):
                errors.append(f"{p.uid}: cell ({x},{y}) is outside the bag")
            elif (x, y) in occupied:
                errors.append(f"{p.uid}: cell ({x},{y}) overlaps {occupied[(x, y)]}")
            else:
                occupied[(x, y)] = p.uid
    known = sum(p.item.supply_cost or 0 for p in bag.items)
    if known > bag.supply_capacity:
        errors.append(f"supply {known} exceeds capacity {bag.supply_capacity}")
    complete = not any(p.item.supply_unknown for p in bag.items)
    if complete and bag.supply_used_displayed is not None and known != bag.supply_used_displayed:
        errors.append(f"supply adds up to {known}, the game displayed {bag.supply_used_displayed}")
    return errors


def _neighbors(bag: Bag) -> tuple[frozenset[int], ...] | None:
    cs = [cells(p) for p in bag.items]
    if any(c is None for c in cs):
        return None
    out = []
    for i, a in enumerate(cs):
        ring = {(x + dx, y + dy) for x, y in a for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}  # 4-adjacency
        out.append(frozenset(j for j, b in enumerate(cs) if j != i and ring & b))
    return tuple(out)


def compile_build(build: Build, mech: Mechanics | None = None) -> Compiled:
    mech = mech or build.mechanics
    errors = validate_bag(build.bag)
    if errors:
        raise ValueError("invalid bag:\n  " + "\n  ".join(errors))
    neighbors = _neighbors(build.bag)
    warnings: list[str] = []
    if neighbors is None:
        warnings.append("bag placements unknown: positional effects cannot be evaluated")
        if mech.weapon_hit_scope == "adjacent":
            raise ValueError("weapon_hit_scope=adjacent needs known placements")
    items: list[CItem] = []
    for i, p in enumerate(build.bag.items):
        by: dict[str, list[Effect]] = {}
        for e in p.effects:
            by.setdefault(e.trigger, []).append(e)
        a = p.attack
        items.append(CItem(
            idx=i, uid=p.uid, is_weapon=p.item.category == "weapon", is_spell=p.item.category == "spell",
            damage=a.damage if a else 0.0, cooldown_ms=a.cooldown_ms if a else None,
            accuracy=a.accuracy if a else 0.0, crit_chance=a.crit_chance if a else 0.0,
            skill_damage=p.skill_damage, skill_cooldown_ms=p.skill_cooldown_ms,
            by_trigger={k: tuple(v) for k, v in by.items()},
        ))
    spells = tuple(c.idx for c in items if c.is_spell)
    if spells and mech.spell_rule == "none":
        warnings.append("spells present but spell_rule=none: spell damage is NOT simulated")
    if mech.burn_damage_per_stack is None:
        warnings.append("burn_damage_per_stack unknown: burn damage is NOT computed, totals are direct damage only")
    if any(e.condition == "player_hp_le_50" for c in items for es in c.by_trigger.values() for e in es) \
            and not build.scripted_player_hp:
        warnings.append("HP-conditional effects present but boss attacks are not simulated and no scripted_player_hp given")
    unsupported = [f"{c.uid}.{e.id}" for c in items for es in c.by_trigger.values() for e in es if e.action == "unsupported"]
    if unsupported:
        warnings.append("active effects that are NOT modelled: " + ", ".join(unsupported))
    ignored = [k for k, v in (("hero", build.hero), ("aura", build.aura), ("artifact", build.artifact),
                              ("pets", build.pets), ("blessings", build.blessings)) if v]
    if ignored:
        warnings.append("recorded but not applied (assumed already inside displayed tooltip values, stacking unknown): "
                        + ", ".join(ignored))
    return Compiled(build.name, tuple(items), neighbors, spells, mech, build.player_hp,
                    build.scripted_player_hp, tuple(warnings))


def with_mechanics(c: Compiled, **overrides: object) -> Compiled:
    return replace(c, mech=replace(c.mech, **overrides))
