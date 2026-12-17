"""Resolve a Profile into the flat structure the combat loop reads."""
from __future__ import annotations

from dataclasses import dataclass, replace

from .data import Effect, Placed, Profile
from .mechanics import Mechanics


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
    is_gear: bool = False               # hero gear (supply 0), not a bag item bought with supply


@dataclass(frozen=True)
class Compiled:
    name: str
    items: tuple[CItem, ...]
    neighbors: tuple[frozenset[int], ...] | None   # per item: items in its slots, or touching it if it has none. None: no placements
    spells: tuple[int, ...]
    mech: Mechanics
    player_hp: float | None                # max HP
    burn_dmg: float                         # static Burn DMG Increase
    passives: tuple[Effect, ...]
    haste_curve: tuple[tuple[int, float], ...]
    weapon_dmg_curve: tuple[tuple[int, float], ...]   # (t_ms, multiplier on weapon damage): Forbidden Power
    scripted_player_hp: tuple[tuple[int, float], ...]
    warnings: tuple[str, ...]
    crit_dmg: float = 1.0                  # weapon crit multiplier is 1 + this unless the mechanics fix one
    crit_rate: float = 0.0
    all_dmg: float = 0.0                   # All DMG Increase, for weapon hits
    boss_dmg: float = 0.0                  # Final DMG dealt to Bosses, for weapon hits


def cells(p: Placed) -> frozenset[tuple[int, int]] | None:
    return p.cells


def validate_bag(profile: Profile) -> list[str]:
    """Return hard errors (cells outside the backpack, supply). The grid format itself rules out overlaps."""
    errors: list[str] = []
    for p in profile.items:
        cs = cells(p)
        if cs is None:
            continue
        if profile.mask is None:
            errors.append(f"{p.uid}: placed but the bag has no mask")
            continue
        for x, y in sorted(cs):
            if not (0 <= y < len(profile.mask) and 0 <= x < len(profile.mask[y]) and profile.mask[y][x] == "#"):
                errors.append(f"{p.uid}: cell ({x},{y}) is outside the bag")
    known = sum(p.item.supply or 0 for p in profile.items)
    if profile.supply is not None and known > profile.supply:
        errors.append(f"supply {known} exceeds capacity {profile.supply}")
    return errors


def _neighbors(profile: Profile) -> tuple[frozenset[int], ...] | None:
    cs = [cells(p) for p in profile.items]
    if any(c is None for c in cs):
        return None
    out = []
    for i, a in enumerate(cs):
        reach = profile.items[i].slots
        if reach is None:       # no slots of its own: the four cells around each of its cells
            reach = {(x + dx, y + dy) for x, y in a for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))}
        out.append(frozenset(j for j, b in enumerate(cs) if j != i and reach & b))
    return tuple(out)


def bag_view_cooldowns(c: "Compiled") -> list[int | None]:
    """Cooldown each item's tooltip shows in the bag: base / (1 + Weapon Haste from the items linked to it)."""
    haste = [0.0] * len(c.items)
    for it in c.items:
        for e in it.by_trigger.get("battle_start", ()):
            if e.action == "weapon_haste":
                for other in c.items:
                    if other.is_weapon and (c.neighbors is None or c.mech.weapon_hit_scope == "all" or other.idx in c.neighbors[it.idx]):
                        haste[other.idx] += e.amount
    return [None if it.cooldown_ms is None else round(it.cooldown_ms / (1.0 + haste[it.idx])) for it in c.items]


def _static_modifiers(items: list[CItem], neighbors: tuple[frozenset[int], ...] | None, mech: Mechanics) -> list[CItem]:
    """Start-of-battle changes that never change during the fight, folded into the weapons' stats:
    weapon_accuracy (linked weapons, in points, capped at 100%) and all_weapon_crit_rate (every weapon)."""
    acc = [0.0] * len(items)
    crit = [0.0] * len(items)
    for it in items:
        for e in it.by_trigger.get("battle_start", ()):
            for other in items:
                if not other.is_weapon:
                    continue
                if e.action == "all_weapon_crit_rate":
                    crit[other.idx] += e.amount
                elif e.action == "weapon_accuracy" and (neighbors is None or mech.weapon_hit_scope == "all"
                                                        or other.idx in neighbors[it.idx]):
                    acc[other.idx] += e.amount
    return [replace(it, accuracy=min(1.0, it.accuracy + acc[it.idx]), crit_chance=min(1.0, it.crit_chance + crit[it.idx]))
            if acc[it.idx] or crit[it.idx] else it for it in items]


def compile_profile(profile: Profile, mech: Mechanics = Mechanics(),
                    hp_curve: tuple[tuple[int, float], ...] = ()) -> Compiled:
    hp_curve = hp_curve or profile.hp_curve
    if mech.burn_damage_per_stack is None and profile.atk is not None:
        mech = replace(mech, burn_damage_per_stack=mech.burn_base_per_atk * profile.atk
                       * (1.0 + profile.boss_dmg if mech.boss_bonus_on_burn else 1.0))
    if mech.debuff_inflict_multiplier is None:
        mech = replace(mech, debuff_inflict_multiplier=1.0 + profile.burn_inflict)
    errors = validate_bag(profile)
    if errors:
        raise ValueError("invalid bag:\n  " + "\n  ".join(errors))
    neighbors = _neighbors(profile)
    warnings: list[str] = []
    if neighbors is None:
        warnings.append("bag placements unknown: positional effects cannot be evaluated")
        if mech.weapon_hit_scope == "linked":
            warnings.append("no bag drawing, so items with weapon effects act on every weapon instead of the linked ones")
            mech = replace(mech, weapon_hit_scope="all")
    items: list[CItem] = []
    for i, p in enumerate(profile.items):
        by: dict[str, list[Effect]] = {}
        for e in p.effects:
            by.setdefault(e.trigger, []).append(e)
        a = p.attack
        items.append(CItem(
            idx=i, uid=p.uid, is_weapon=p.item.category == "weapon", is_spell=p.item.category == "spell",
            damage=a.damage if a else 0.0, cooldown_ms=a.cooldown_ms if a else None,
            accuracy=_accuracy(a.accuracy, profile.accuracy, mech) if a else 0.0, crit_chance=a.crit_chance if a else 0.0,
            skill_damage=p.skill_damage, skill_cooldown_ms=p.skill_cooldown_ms,
            by_trigger={k: tuple(v) for k, v in by.items()}, is_gear=p.item.supply == 0,
        ))
    items = _static_modifiers(items, neighbors, mech)
    spells = tuple(c.idx for c in items if c.is_spell)
    if spells and mech.spell_rule == "none":
        warnings.append("spells present but spell_rule=none: spell damage is NOT simulated")
    if mech.burn_damage_per_stack is None:
        warnings.append("no ATK in the profile's stats: burn damage is NOT computed, totals are direct damage only")
    conds = {e.condition for c in items for es in c.by_trigger.values() for e in es} | {e.condition for e in profile.passives}
    if "player_hp_below_half" in conds and not hp_curve:
        warnings.append("effects depend on the player's HP, but neither the hero nor --fight provides an HP curve")
    if "enemy_hp_le_half" in conds:
        warnings.append("effects depend on the enemy's HP: they only apply when --enemy-hp is given")
    unsupported = [f"{c.uid}.{e.id}" for c in items for es in c.by_trigger.values() for e in es if e.action == "unsupported"]
    if unsupported:
        warnings.append("active effects that are NOT modelled: " + ", ".join(unsupported))
    if any(p.item.supply is None for p in profile.items):
        warnings.append("supply cost unknown for: " + ", ".join(p.uid for p in profile.items if p.item.supply is None))
    if profile.unapplied:
        warnings.append("referenced but not applied (assumed already inside tooltip values): " + ", ".join(profile.unapplied))
    return Compiled(profile.name, tuple(items), neighbors, spells, mech, profile.hp, profile.burn_dmg,
                    profile.passives, _haste_curve(profile, mech, hp_curve), _forbidden_power(profile, mech, hp_curve),
                    hp_curve, tuple(warnings), crit_dmg=profile.crit_dmg, crit_rate=profile.crit_rate,
                    all_dmg=profile.all_dmg, boss_dmg=profile.boss_dmg)


def _accuracy(item: float, hero: float, mech: Mechanics) -> float:
    if not hero or mech.hero_accuracy == "off":
        return item
    return max(0.0, item + hero if mech.hero_accuracy == "points" else item * (1.0 + hero))


def _forbidden_power(profile: Profile, mech: Mechanics, hp_curve: tuple[tuple[int, float], ...]) -> tuple[tuple[int, float], ...]:
    """(t_ms, 1 + cap x missing HP fraction), the Forbidden Power multiplier on weapon DMG and Haste.

    The HP curve is a step function, so this is one too. With forbidden_power_from_first_loss, the
    HP missing at battle start (Darkan opens at half HP) does not count until HP first drops.
    """
    if not profile.forbidden_power or profile.hp is None or not hp_curve:
        return ((0, 1.0),)
    out = [(0, 1.0)]
    for t, h in hp_curve:
        if t == 0 and mech.forbidden_power_from_first_loss:
            continue
        v = 1.0 + profile.forbidden_power * max(0.0, 1.0 - h / profile.hp)
        if t == 0:
            out[0] = (0, v)
        elif v != out[-1][1]:
            out.append((t, v))
    return tuple(out)


def _haste_curve(profile: Profile, mech: Mechanics, hp_curve: tuple[tuple[int, float], ...]) -> tuple[tuple[int, float], ...]:
    """(t_ms, speed) for every cooldown. Factors multiply: Item Haste, haste blessings (unconditional,
    or switching on when HP drops below half), and Forbidden Power, which follows missing HP."""
    speed = 1.0 + profile.item_haste
    hastes = [e for e in profile.passives if e.action == "haste"]
    for e in hastes:
        if not e.condition:
            speed *= 1.0 + e.amount
    below_half = None
    if profile.hp is not None:
        below_half = next((t for t, h in hp_curve if h < 0.5 * profile.hp), None)
    def at(t: int) -> float:
        v = speed
        if below_half is not None and t >= below_half:
            for e in hastes:
                if e.condition == "player_hp_below_half":
                    v *= 1.0 + e.amount
        return v * [f for ts, f in fp if ts <= t][-1]
    fp = _forbidden_power(profile, mech, hp_curve)
    times = sorted({0, *(t for t, _ in fp), *([below_half] if below_half is not None else [])})
    curve = [(0, at(0))]
    for t in times[1:]:
        if at(t) != curve[-1][1]:
            curve.append((t, at(t)))
    return tuple(curve)


def with_mechanics(c: Compiled, **overrides: object) -> Compiled:
    return replace(c, mech=replace(c.mech, **overrides))
