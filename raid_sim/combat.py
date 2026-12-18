"""Discrete-event combat loop.

Time is integer milliseconds. Events are ordered by (time, phase, insertion
sequence), so a run is fully determined by the compiled build and the roll
source. Effects triggered by an event are resolved immediately, depth-first,
inside that event (assumption). Reactions to burn infliction are never
themselves reacted to, which bounds the recursion.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass
from enum import IntEnum

from . import status
from .compile import Compiled
from .damage import Rolls, resolve_hit
from .data import Effect


class Ev(IntEnum):
    BATTLE_START = 0
    STATUS_TICK = 1
    PERIODIC = 2
    SKILL_CAST = 3
    BASIC_ATTACK = 4
    BATTLE_END = 5


@dataclass
class Result:
    name: str
    duration_ms: int
    end_ms: int
    ended_by: str                   # "time" | "enemy_dead"
    uids: tuple[str, ...]
    direct: list[float]
    attacks: list[int]
    hits: list[int]
    crits: list[int]
    skill_casts: list[int]
    burn: status.Burn
    burn_known: bool
    enemy_hp_left: float | None
    player_hp: float | None
    block: float
    # With record=True, every damage instance and status change in time order:
    # (t_ms, source uid, kind, damage, burn stacks after).
    # kind: hit | crit | miss | skill | skill_crit | skill_miss | burn | burn_crit | inflict
    events: list[tuple[int, str, str, float, float]] | None
    # Moments a condition switches on: (t_ms, label).
    marks: list[tuple[int, str]]

    def total(self) -> float:
        """Direct damage, plus burn damage only when a burn formula was supplied."""
        return sum(self.direct) + (sum(self.burn.damage) if self.burn_known else 0.0)


def simulate(c: Compiled, duration_ms: int, rolls: Rolls, enemy_hp: float | None = None,
             trace: list[str] | None = None, enemy_dies: bool = True, record: bool = False) -> Result:
    """enemy_hp is the enemy's max HP. With enemy_dies=False (raid boss) it only feeds HP conditions.
    record=True fills Result.events (about 15% slower, so Monte Carlo leaves it off)."""
    m = c.mech
    items = c.items
    n = len(items)
    tick_src = n                                    # burn slot for the periodic tick
    direct = [0.0] * n
    attacks = [0] * n
    hits = [0] * n
    crits = [0] * n
    skill_casts = [0] * n
    haste = [0.0] * n
    added = [0.0] * n                               # damage gained during the fight (Longsword)
    burn = status.new_burn(n)
    burn.dmg_bonus = c.burn_dmg
    burn_crit = c.crit_rate if m.burn_crit_from_crit_rate else 0.0
    burn_crit_mult = m.burn_crit_multiplier if m.burn_crit_multiplier is not None else 1.0 + c.crit_dmg
    # Mythic Primal Flame: a burn that crits deals its damage twice.
    crit_times = 2 if any(e.action == "burn_crit_twice" for it in items for e in it.by_trigger.get("passive", ())) else 1
    crit_ramp = sum(e.amount for it in items for e in it.by_trigger.get("passive", ()) if e.action == "burn_crit_rate")
    if not m.burn_crit_accumulates:
        burn_crit += crit_ramp
    hp = c.player_hp
    enemy_max = enemy_hp
    block = 0.0
    spell_ptr = 0
    scripted = c.scripted_player_hp
    passives = [e for it in items for e in it.by_trigger.get("passive", ()) if e.action == "burn_dmg_bonus"]
    passives += [e for e in c.passives if e.action == "burn_dmg_bonus"]
    reactors = [(it.idx, e) for it in items for e in it.by_trigger.get("on_item_inflict_burn", ())]
    weapon_hit_fx = [(it.idx, e) for it in items for e in it.by_trigger.get("on_weapon_hit", ())]

    events: list[tuple[int, str, str, float, float]] | None = [] if record else None
    marks: list[tuple[int, str]] = [(ts, f"cooldowns x{v:.2f}") for ts, v in c.haste_curve if ts > 0]
    if c.player_hp is not None:
        for frac, label in ((0.5, "player HP < 50%"), (0.25, "player HP <= 25%")):
            ts = next((t for t, h in scripted if (h < frac * c.player_hp if frac == 0.5 else h <= frac * c.player_hp * (1 + 1e-9))), None)
            if ts is not None:
                marks.append((ts, label))
    enemy_half_marked = False
    heap: list[tuple[int, int, int, int, int, int]] = []
    seq = 0

    def push(t: int, kind: Ev, idx: int = -1, aux: int = 0) -> None:
        nonlocal seq
        # BATTLE_START always first. BATTLE_END sorts before or after same-time events
        # depending on whether an action landing exactly at the limit counts.
        phase = -2 if kind is Ev.BATTLE_START else (99 if m.end_inclusive else -1) if kind is Ev.BATTLE_END else int(kind)
        heapq.heappush(heap, (t, phase, seq, int(kind), idx, aux))
        seq += 1

    def log(t: int, msg: str) -> None:
        if trace is not None:
            trace.append(f"{t:>6} ms  {msg}")

    def cur_hp(t: int) -> float | None:
        if not scripted:
            return hp
        v = scripted[0][1]
        for ts, h in scripted:
            if ts > t:
                break
            v = h
        return v

    def cond(e: Effect, t: int) -> bool:
        if not e.condition:
            return True
        if e.condition == "enemy_hp_le_half":
            return enemy_max is not None and enemy_hp <= 0.5 * enemy_max
        # player_hp_below_half: strict, exactly half of max HP does not count (tooltip readings).
        h = cur_hp(t)
        return h is not None and c.player_hp is not None and h < 0.5 * c.player_hp

    def cooldown(i: int, base: int) -> int:
        # Weapon Haste divides the cooldown, as the bag tooltips show (2 s -> 1.7 s with two gloves).
        return base if haste[i] == 0.0 else max(1, round(base / (1.0 + haste[i])))

    segs = c.haste_curve or ((0, 1.0),)
    fp = c.weapon_dmg_curve or ((0, 1.0),)
    crit_mult = m.crit_multiplier if m.crit_multiplier is not None else 1.0 + c.crit_dmg

    def weapon_mult(i: int, t: int) -> float:
        """Forbidden Power on weapon damage: the multiplier in force at t."""
        if not items[i].is_weapon:
            return 1.0
        v = 1.0
        for ts, f in fp:
            if ts > t:
                break
            v = f
        if m.low_hp_dmg_on_weapons:
            v += sum(e.amount for e in c.passives if e.condition == "player_hp_below_half" and cond(e, t))
        if m.all_dmg_on_weapons:
            v += c.all_dmg
        return v * (1.0 + c.boss_dmg) if m.boss_bonus_on_weapons else v

    def skill_at(t: int, work: float) -> int:
        return (after(t, work) if m.skill_cooldown_hasted else round(t + work)) + m.skill_delay_ms

    def after(t: int, work: float) -> int:
        """Time at which `work` ms of cooldown, started at t, completes under the profile's haste curve."""
        i = max(k for k, (ts, _) in enumerate(segs) if ts <= t)
        now = float(t)
        while True:
            speed = segs[i][1]
            if i + 1 == len(segs) or now + work / speed <= segs[i + 1][0]:
                return round(now + work / speed)
            work -= (segs[i + 1][0] - now) * speed
            now = segs[i + 1][0]
            i += 1

    def in_scope(owner: int, other: int) -> bool:
        return m.weapon_hit_scope == "all" or other in c.neighbors[owner]  # type: ignore[index]

    def damage_enemy(dmg: float, t: int) -> None:
        nonlocal enemy_hp, enemy_half_marked
        if enemy_hp is None:
            return
        enemy_hp -= dmg
        if not enemy_half_marked and enemy_max is not None and enemy_hp <= 0.5 * enemy_max:
            enemy_half_marked = True
            marks.append((t, "enemy HP <= 50%"))

    def hurt(src: int, dmg: float, t: int) -> None:
        direct[src] += dmg
        damage_enemy(dmg, t)

    def do_inflict(src: int, amount: float, t: int, reactive: bool = False, mult: float = 1.0) -> None:
        amt = status.inflict(burn, src, amount, mult)
        if events is not None:
            events.append((t, items[src].uid, "inflict", 0.0, burn.stacks))
        log(t, f"burn +{amt:g} by {items[src].uid}{' (reaction)' if reactive else ''} -> {burn.stacks:g}")
        if reactive:
            if m.reaction_procs_burn:
                burn_proc(src, t, infliction=True)      # credited to the reacting item, like a gloves infliction
            return
        for j, e in reactors:
            # "On <> Item Inflicting Burn": only the items in the reactor's slots count.
            if (j != src or m.burn_reaction_includes_self) and (j == src or in_scope(j, src)):
                do_inflict(j, e.amount, t, reactive=True)

    def do_activate(src: int, t: int, sure_crit: bool = False) -> None:
        nonlocal enemy_hp, burn_crit
        bonus = sum(e.amount for e in passives if cond(e, t))
        crit = burn.stacks > 0 and (sure_crit or rolls(burn_crit, "burn:crit"))
        if m.burn_crit_accumulates:
            burn_crit = min(1.0, burn_crit + crit_ramp)
        who = items[src].uid if src < n else "tick"
        for _ in range(crit_times if crit else 1):
            dmg = status.activate(burn, src, m.burn_damage_per_stack, bonus, m.burn_activation_consumes,
                                  burn_crit_mult if crit else 1.0)
            damage_enemy(dmg, t)
            if events is not None:
                events.append((t, who, "burn_crit" if crit else "burn", dmg, burn.stacks))
        log(t, f"burn {'CRIT' if crit else 'proc'} by {who}: stacks={burn.stacks:g} bonus={bonus + burn.dmg_bonus:.2f} "
               + (f"dmg={dmg:,.0f}" if m.burn_damage_per_stack is not None else "dmg=UNKNOWN"))

    def apply(e: Effect, owner: int, t: int) -> None:
        nonlocal hp, block
        if not cond(e, t):
            return
        if e.action == "inflict_burn":
            do_inflict(owner, e.amount, t)
        elif e.action == "activate_burn":
            for _ in range(e.times):
                if m.activate_burn_rolls:
                    burn_proc(owner, t)
                else:
                    do_activate(owner, t, m.skill_burn_always_crits)
        elif e.action == "inflict_common_debuff":
            # Only Burn is modelled, so "most common debuff" is Burn whenever any is present.
            if rolls(e.chance, f"{items[owner].uid}:{e.id}") and (burn.stacks > 0 or not m.common_debuff_requires_existing):
                do_inflict(owner, e.amount, t, mult=m.debuff_inflict_multiplier)
                if m.debuff_infliction_procs_burn:
                    burn_proc(owner, t, infliction=True)
        elif e.action == "weapon_haste":
            for it in items:
                if it.is_weapon and in_scope(owner, it.idx):
                    haste[it.idx] += e.amount
        elif e.action == "self_haste":
            haste[owner] += e.amount
        elif e.action == "self_damage_add":
            if rolls(e.chance, f"{items[owner].uid}:{e.id}"):
                added[owner] += e.amount
        elif e.action == "burn_dmg_bonus":
            burn.dmg_bonus += e.amount
        elif e.action == "hp_for_block":
            if hp is not None:
                hp -= e.hp_cost
            block += e.amount
            log(t, f"{items[owner].uid}: -{e.hp_cost:,.0f} HP, +{e.amount:,.0f} block")

    def weapon_hit(i: int, t: int) -> None:
        for j, e in weapon_hit_fx:
            if in_scope(j, i):
                apply(e, j, t)

    p_inflict = m.burn_proc_chance if m.infliction_proc_chance is None else m.infliction_proc_chance
    p_hit_inflict = p_inflict if m.hit_infliction_proc_chance is None else m.hit_infliction_proc_chance

    def burn_proc(i: int, t: int, infliction: bool = False, chance: float | None = None) -> None:
        # Burn tooltip: "When hit, 50% chance to take DMG". No roll is spent while there is no burn.
        p = chance if chance is not None else p_inflict if infliction else m.burn_proc_chance
        if burn.stacks > 0 and rolls(p, items[i].uid + ":burn"):
            do_activate(i, t)

    def strike(i: int, t: int) -> None:
        it = items[i]
        attacks[i] += 1
        hit, crit, dmg = resolve_hit(it.damage + added[i], it.accuracy, it.crit_chance, crit_mult,
                                     m.direct_multiplier * weapon_mult(i, t), rolls, it.uid)
        log(t, f"{it.uid} attack: " + (f"{'CRIT' if crit else 'hit'} {dmg:,.0f}" if hit else "MISS"))
        if events is not None:
            events.append((t, it.uid, ("crit" if crit else "hit") if hit else "miss", dmg if hit else 0.0, burn.stacks))
        if not hit:
            return
        hits[i] += 1
        crits[i] += crit
        hurt(i, dmg, t)
        for e in it.by_trigger.get("on_hit", ()):
            apply(e, i, t)
            if m.hit_infliction_procs_burn and e.action == "inflict_burn":
                burn_proc(i, t, infliction=True, chance=p_hit_inflict)
        if it.is_weapon or (it.is_spell and m.spells_count_as_weapon_hits):
            weapon_hit(i, t)
        burn_proc(i, t)

    push(0, Ev.BATTLE_START)
    push(duration_ms, Ev.BATTLE_END)
    end_ms = duration_ms
    ended_by = "time"
    while heap:
        t, _, _, kind, i, aux = heapq.heappop(heap)
        if kind == Ev.BATTLE_END:
            break
        if kind == Ev.BATTLE_START:
            for it in items:
                for e in it.by_trigger.get("battle_start", ()):
                    apply(e, it.idx, t)
            for it in items:
                if it.cooldown_ms is not None and it.damage > 0:
                    if it.is_gear and m.gear_opening_attack_ms is not None:
                        push(m.gear_opening_attack_ms, Ev.BASIC_ATTACK, it.idx)
                    else:
                        push(after(0, cooldown(it.idx, it.cooldown_ms) * m.first_attack_fraction), Ev.BASIC_ATTACK, it.idx)
                if it.skill_cooldown_ms is not None:
                    push(skill_at(0, it.skill_cooldown_ms * m.first_skill_fraction), Ev.SKILL_CAST, it.idx)
                for k, e in enumerate(it.by_trigger.get("every", ())):
                    push(after(0, e.period_ms), Ev.PERIODIC, it.idx, k)
            if m.burn_tick_ms:
                push(m.burn_tick_ms, Ev.STATUS_TICK)
        elif kind == Ev.STATUS_TICK:
            do_activate(tick_src, t)
            push(t + m.burn_tick_ms, Ev.STATUS_TICK)  # type: ignore[operator]
        elif kind == Ev.PERIODIC:
            e = items[i].by_trigger["every"][aux]
            apply(e, i, t)
            push(after(t, e.period_ms), Ev.PERIODIC, i, aux)
        elif kind == Ev.SKILL_CAST:
            it = items[i]
            skill_casts[i] += 1
            hit, crit, dmg = resolve_hit(it.skill_damage or 0.0, it.accuracy if m.skill_uses_accuracy else 1.0,
                                         it.crit_chance, crit_mult, m.direct_multiplier * weapon_mult(i, t), rolls,
                                         it.uid + ":skill", m.skill_can_crit)
            log(t, f"{it.uid} skill: " + (f"{'CRIT' if crit else 'hit'} {dmg:,.0f}" if hit else "MISS"))
            if events is not None:
                events.append((t, it.uid, ("skill_crit" if crit else "skill") if hit else "skill_miss", dmg if hit else 0.0, burn.stacks))
            if hit:
                hurt(i, dmg, t)
                for e in it.by_trigger.get("on_skill_hit", ()):
                    apply(e, i, t)
                burn_proc(i, t)
            # the next cooldown runs from the end of the previous one, not from the moment the damage landed
            push(skill_at(t - m.skill_delay_ms, it.skill_cooldown_ms), Ev.SKILL_CAST, i)  # type: ignore[arg-type]
        elif kind == Ev.BASIC_ATTACK:
            it = items[i]
            for e in it.by_trigger.get("on_attack", ()):
                if e.action == "activate_spell" and c.spells and m.spell_rule != "none":
                    if m.spell_rule == "all":
                        for s in c.spells:
                            strike(s, t)
                    else:                           # round_robin
                        strike(c.spells[spell_ptr % len(c.spells)], t)
                        spell_ptr += 1
            strike(i, t)
            push(after(t, cooldown(i, it.cooldown_ms)), Ev.BASIC_ATTACK, i)  # type: ignore[arg-type]
        if enemy_dies and enemy_hp is not None and enemy_hp <= 0:
            end_ms, ended_by = t, "enemy_dead"
            log(t, "enemy dead")
            marks.append((t, "enemy dead"))
            break
    return Result(c.name, duration_ms, end_ms, ended_by, tuple(it.uid for it in items), direct, attacks, hits,
                  crits, skill_casts, burn, m.burn_damage_per_stack is not None, enemy_hp, hp, block, events,
                  sorted(marks))
