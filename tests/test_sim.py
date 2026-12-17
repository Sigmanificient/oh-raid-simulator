"""Mechanics tests. Run: python -m unittest discover -s tests  (or pytest)."""
from __future__ import annotations

import unittest
from dataclasses import replace
from pathlib import Path

import tomllib

from raid_sim import evaluate, status
from raid_sim.combat import simulate
from raid_sim.compile import bag_view_cooldowns, validate_bag, with_mechanics
from raid_sim.compile import compile_profile as _compile_profile
from raid_sim.damage import ScriptedRolls, SeededRolls, expected_hit
from raid_sim.data import Hero, load_game, load_hp_curve, load_profile, parse_profile
from raid_sim.mechanics import Mechanics

ROOT = Path(__file__).parent.parent
# The unit tests below script exact event sequences, so they pin the plain rule set: no opening gear
# attack, burn crit from 0 at x2, guaranteed "Activate Burn" procs, no boss or low-HP factors.
PLAIN = Mechanics(gear_opening_attack_ms=None, skill_burn_always_crits=False, boss_bonus_on_weapons=False,
                  all_dmg_on_weapons=False, burn_crit_multiplier=2.0, burn_crit_from_crit_rate=False,
                  activate_burn_rolls=False, low_hp_dmg_on_weapons=False, boss_bonus_on_burn=False,
                  skill_cooldown_hasted=True, skill_delay_ms=0)


def compile_profile(p, mech=None, *a, **k):
    return _compile_profile(p, PLAIN if mech is None else mech, *a, **k)

GAME = load_game()
GAME = replace(GAME, backpacks={**GAME.backpacks, "grid": ("###", "###")},
               heroes={**GAME.heroes, "tiny": Hero(((1, 3),), ()), "drain": Hero(((1, 99),), ((0, 0.5), (3000, 0.4)), forbidden_power=0.25)})


def profile(items: list[dict] | dict[str, dict], bag: str = "", **top: object):
    """items: a list gets the codes I0, I1, ...; bag: grid drawing on the 3x2 test backpack."""
    if isinstance(items, list):
        items = {f"I{k}": e for k, e in enumerate(items)}
    raw = {"name": "t", "backpack": "grid" if bag else "wizard_backpack", "bag": bag, "items": items, **top}
    return parse_profile(raw, GAME)


def atk(dmg: float = 100.0, cd: float = 2.0, acc: float = 1.0, crit: float = 0.0) -> dict:
    return {"damage": dmg, "cooldown": cd, "accuracy": acc, "crit": crit}


ALWAYS = ScriptedRolls((), default=True)


class Bag(unittest.TestCase):
    def test_grid_errors_and_supply(self) -> None:
        club = {"ref": "club", **atk()}
        outside = profile({"C1": club}, bag=".. .. ..\nC1 .. ..\nC1 .. ..")              # third row is not in the backpack
        self.assertTrue(any("outside the bag" in e for e in validate_bag(outside)))
        for bad in ("C1 C1 C1", "C1 .. ..\n.. C1 ..", "C1 X .."):                         # wrong shape, not contiguous, bad token
            with self.assertRaises(ValueError):
                profile({"C1": club}, bag=bad)
        with self.assertRaises(ValueError):
            profile({"C1": club}, bag="C1 ZZ ..\nC1 .. ..")                               # code without an [items] entry
        full = profile({"C1": club, "C2": club}, bag="C1 C2 ..\nC1 C2 ..", hero={"ref": "tiny", "stars": 1})
        self.assertTrue(any("exceeds capacity 3" in e for e in validate_bag(full)))
        with self.assertRaises(ValueError):
            compile_profile(full)
        with self.assertRaises(ValueError):
            profile([], hero={"ref": "tiny", "stars": 2})                                 # supply at 2 stars unknown

    def test_rotation_and_adjacency(self) -> None:
        p = profile({"C1": {"ref": "club", **atk()}, "GL": {"ref": "gloves_of_plague", "grade": "epic"},
                     "RG": {"ref": "garnet_ring", "grade": "epic", **atk()}}, bag="C1 C1 ..\nGL .. RG")   # club lying down
        self.assertEqual(validate_bag(p), [])
        links = compile_profile(p).neighbors
        self.assertEqual(links[1], frozenset({2}))      # epic gloves reach two cells sideways: the ring, not the club above
        self.assertEqual(links[0], frozenset({1}))      # an item without slots is linked to what touches it

    def test_items_are_directional(self) -> None:
        def links(**gloves: object) -> frozenset[int]:
            items = {"RG": {"ref": "garnet_ring", "grade": "epic", **atk()}, "GL": {"ref": "gloves_of_plague", "grade": "rare", **gloves},
                     "AR": {"ref": "archmages_ring", "grade": "rare", **atk()}}
            return compile_profile(profile(items, bag="RG .. ..\nGL AR ..")).neighbors[1]
        self.assertEqual(links(), frozenset({2}))               # upright: slots left and right -> the ring beside
        self.assertEqual(links(rot=90), frozenset({0}))         # turned: slots above and below -> the ring above
        # a straight item fits the same cells at 0 and 180; its slots flip with it
        flame = {"ref": "primal_flame", "grade": "legendary", **atk(), "skill": {"damage": 0, "cooldown": 9.0}}
        def tip(**pf: object) -> frozenset[tuple[int, int]]:
            g = replace(GAME, backpacks={**GAME.backpacks, "grid": ("###", "###", "###", "###", "###")})
            raw = {"name": "t", "backpack": "grid", "bag": ".. .. ..\n.. PF ..\n.. PF ..\n.. PF ..\n.. .. ..", "items": {"PF": {**flame, **pf}}}
            return parse_profile(raw, g).items[0].slots
        self.assertIn((1, 0), tip())                            # slot above the tip
        self.assertIn((1, 4), tip(rot=180))                     # upside down: below
        self.assertNotIn((1, 0), tip(rot=180))
        with self.assertRaises(ValueError):
            tip(rot=90)                                         # drawn upright, cannot be lying down

    def test_l_shaped_item_and_its_slot(self) -> None:
        g = replace(GAME, backpacks={**GAME.backpacks, "grid": ("####", "####", "####")})
        def dog(bag: str, **entry: object):
            raw = {"name": "t", "backpack": "grid", "bag": bag, "items": {"DG": {"ref": "friendly_dog", **atk(), **entry}}}
            return parse_profile(raw, g).items[0].slots
        self.assertEqual(dog(".. .. DG ..\n.. DG DG ..\n.. .. .. .."), frozenset({(0, 1)}))       # left of the lower row
        # turned 270: the two cells in line with the slot now run downwards, the slot continues below them
        self.assertEqual(dog(".. DG DG ..\n.. .. DG ..\n.. .. .. .."), frozenset({(2, 2)}))
        with self.assertRaises(ValueError):
            dog(".. DG DG DG\n.. .. .. ..\n.. .. .. ..")                                          # three in a row is not the dog
        self.assertFalse([k for k, v in GAME.items.items() if v.shape is None and v.category != "spell" and k != "training_staff"])

    def test_crit_dmg_stat_sets_weapon_crit_multiplier(self) -> None:
        club = [{"ref": "club", **atk(crit=1.0)}]
        base = simulate(compile_profile(profile(club)), 3_000, ALWAYS).direct[0]               # one hit, at 2 s
        self.assertEqual(base, 200.0)                                                          # Crit DMG 100% -> x2
        big = simulate(compile_profile(profile(club, stats={"crit_dmg": 1.2895})), 3_000, ALWAYS).direct[0]
        self.assertAlmostEqual(big, 228.95)
        fixed = compile_profile(profile(club, stats={"crit_dmg": 1.2895}), Mechanics(crit_multiplier=2.0))
        self.assertEqual(simulate(fixed, 3_000, ALWAYS).direct[0], 200.0)                    # an explicit mechanic wins

    def test_jblazer_profile(self) -> None:
        j = load_profile(ROOT / "profiles" / "jblazer.toml")
        self.assertEqual(validate_bag(j), [])
        self.assertEqual((sum(p.item.supply or 0 for p in j.items), j.supply), (11, 11))
        self.assertEqual(len(j.mask) * len(j.mask[0]), 48)
        c = compile_profile(j)
        linked = {c.items[k].uid for k in c.neighbors[[i.uid for i in c.items].index("G1")]}
        self.assertEqual(linked, {"TS", "LS", "PF", "GL"})                                  # two cells each side, same row
        by = {it.uid: it for it in c.items}
        # Lightning Gloves (row below G1): +10 accuracy points on their linked weapons; Mighty Warrior's
        # Ring: +5% crit on every weapon.
        self.assertAlmostEqual(by["TS"].accuracy, 0.85 - 0.06 + 0.10)                    # Darkan -6, gloves +10
        self.assertAlmostEqual(by["AR"].accuracy, 0.85 - 0.06)                           # not linked to the gloves
        self.assertTrue(all(abs(it.crit_chance - 0.45) < 1e-9 for it in c.items if it.is_weapon))

    def test_basil_profile(self) -> None:
        b = load_profile(ROOT / "profiles" / "basil.toml")
        self.assertEqual(validate_bag(b), [])
        self.assertEqual((sum(p.item.supply or 0 for p in b.items), b.supply), (10, 10))   # Darkan at 0 stars
        c = compile_profile(b)
        linked = lambda code: {c.items[j].uid for j in c.neighbors[[i.uid for i in c.items].index(code)]}
        self.assertEqual(linked("G1"), {"A2", "PF", "LS", "TS"})
        self.assertEqual(linked("BG"), {"AR", "PF", "LS", "TS"})
        by = {it.uid: it for it in c.items}
        self.assertAlmostEqual(by["TS"].accuracy, 0.85 - 0.06 + 0.10)
        self.assertAlmostEqual(by["CL"].accuracy, 0.80 - 0.06)                              # out of the gloves' reach

    def test_jailer_profile(self) -> None:
        j = load_profile(ROOT / "profiles" / "jailer.toml")
        self.assertEqual(validate_bag(j), [])
        self.assertEqual((sum(p.item.supply or 0 for p in j.items), j.supply), (12, 12))   # Darkan at 2 stars
        c = compile_profile(j)
        linked = lambda code: {c.items[k].uid for k in c.neighbors[[i.uid for i in c.items].index(code)]}
        self.assertEqual(linked("G1"), {"AS", "TS", "PF", "GR"})
        self.assertEqual(linked("G2"), {"AS", "TS", "PF", "AR"})

    def test_shipped_profiles(self) -> None:
        s = load_profile(ROOT / "profiles" / "sigma.toml")
        self.assertEqual(validate_bag(s), [])
        self.assertEqual((sum(p.item.supply or 0 for p in s.items), s.supply), (11, 11))                # 11 from Darkan at 1 star
        self.assertEqual({p.uid: len(p.cells) for p in s.items}["AS"], 4)
        c = compile_profile(s)
        linked = lambda code: {c.items[j].uid for j in c.neighbors[[i.uid for i in c.items].index(code)]}
        self.assertEqual(linked("G1"), {"AS", "LS", "PF", "GR"})                              # as highlighted in game
        self.assertEqual(linked("PF"), {"G1", "G2", "GR", "AR"})
        self.assertEqual(sum(u.startswith("artifact ") for u in s.unapplied), 7)
        self.assertEqual(s.hp_curve[0], (0, 12.21e6))
        self.assertEqual(compile_profile(s).scripted_player_hp, s.hp_curve)                    # used without --fight
        self.assertIsNone(compile_profile(load_profile(ROOT / "profiles" / "rebecca.toml")).neighbors)

    def test_grade_gates_effects_and_artifact_adds(self) -> None:
        by = {p.uid: {e.id: e for e in p.effects} for p in load_profile(ROOT / "profiles" / "sigma.toml").items}
        self.assertNotIn("enemy_hp50_burn", by["G1"])                         # epic+2
        self.assertIn("enemy_hp50_burn", by["G2"])                            # legendary+2
        self.assertNotIn("burn_crit_double", by["PF"])                        # mythic only
        self.assertEqual(by["PF"]["basic_burn"].amount, 4.5)                  # 1.5 + Flameheart 3
        with self.assertRaises(ValueError):
            profile([{"ref": "garnet_ring"}])                                 # gear needs a grade

    def test_bad_references_and_fields_rejected(self) -> None:
        for bad in ([{"ref": "nope"}], [{"ref": "club", "dmg": 1}]):
            with self.assertRaises(ValueError):
                profile(bad)
        for top in ({"pets": [{"ref": "dodo"}]}, {"blessings": {"luck": 1}}, {"stats": {"mana": 1}}, {"supply": 9}):
            with self.assertRaises(ValueError):
                profile([], **top)


class Timing(unittest.TestCase):
    def one(self, cd: float, **mech: object):
        return with_mechanics(compile_profile(profile([{"ref": "club", **atk(cd=cd)}])), **mech)

    def test_cooldown_count(self) -> None:
        self.assertEqual(simulate(self.one(2.0), 15_000, ALWAYS).attacks, [7])          # 2s..14s

    def test_boundary_at_limit(self) -> None:
        self.assertEqual(simulate(self.one(3.0), 15_000, ALWAYS).attacks, [4])          # 15.000 excluded
        self.assertEqual(simulate(self.one(3.0, end_inclusive=True), 15_000, ALWAYS).attacks, [5])

    def test_zero_duration(self) -> None:
        self.assertEqual(simulate(self.one(2.0, first_attack_fraction=0.0), 0, ALWAYS).attacks, [0])
        self.assertEqual(simulate(self.one(2.0, first_attack_fraction=0.0, end_inclusive=True), 0, ALWAYS).attacks, [1])

    def test_early_death(self) -> None:
        r = simulate(self.one(2.0), 30_000, ALWAYS, enemy_hp=250.0)
        self.assertEqual((r.ended_by, r.end_ms, r.attacks), ("enemy_dead", 6000, [3]))

    def test_haste_from_stats_and_blessing(self) -> None:
        club = [{"ref": "club", **atk()}]
        fast = compile_profile(profile(club, stats={"item_haste": 1.0}))
        self.assertEqual(simulate(fast, 15_000, ALWAYS).attacks[0], 14)                   # every 1 s: 1..14
        # Hero opens at half HP and drops to 40% at 3 s. Forbidden Power cap 0.25 + blessing 1.42 = 1.67:
        # nothing before the first loss, then 1 + 1.67 x 0.6 = 2.0 from 3 s.
        p = profile(club, hero={"ref": "drain", "stars": 1}, stats={"hp": 100.0}, blessings={"forbidden_power": 142})
        c = compile_profile(p)
        self.assertEqual(len(c.haste_curve), 2)
        self.assertEqual(c.haste_curve[0], (0, 1.0))
        self.assertAlmostEqual(c.haste_curve[1][1], 2.002, places=6)
        self.assertEqual(c.weapon_dmg_curve, c.haste_curve)                              # same multiplier on weapon DMG
        # 2 s cooldown: first at 2.0; next has 1 s at x1 then 0.5 s at x2 -> 3.5; then every ~1 s up to 14.5
        self.assertEqual(simulate(c, 15_000, ALWAYS).attacks[0], 13)
        with self.assertRaises(ValueError):                                              # blessing without the ability
            profile(club, stats={"hp": 100.0}, blessings={"forbidden_power": 40})

    def test_forbidden_power_reproduces_measured_fire_times(self) -> None:
        sigma = compile_profile(load_profile(ROOT / "profiles" / "sigma.toml"))
        segs = sigma.haste_curve
        def fires(cd: float) -> list[float]:
            out, acc, t, dt = [], 0.0, 0.0, 0.002
            while t < 15.0:
                acc += [v for ts, v in segs if ts <= t * 1000][-1] * dt
                t += dt
                if acc >= cd:
                    out.append(t)
                    acc -= cd
            return out
        with open(ROOT / "observations" / "2026-12-16-item-fire-times.toml", "rb") as f:
            obs = tomllib.load(f)
        cds = {"infernal_shield": 5.0, "club": 2.0, "longsword": 1.6, "training_sword": 1.8, "garnet_ring": 4.1}
        errs = [min(abs(o - x) for x in fires(cd)) for fight in obs["fight"] for k, cd in cds.items() for o in fight.get(k, ())]
        rms = (sum(e * e for e in errs) / len(errs)) ** 0.5
        self.assertLess(rms, 0.2)                     # the old fitted two-step curve gave 0.31 s
        self.assertGreater(len(errs), 150)

    def test_haste(self) -> None:
        p = profile({"C1": {"ref": "club", **atk(cd=2.2)}, "GL": {"ref": "gloves_of_plague", "grade": "epic"}}, bag="C1 GL ..\nC1 .. ..")
        c = compile_profile(p)
        self.assertEqual(bag_view_cooldowns(c)[0], 2000)                                  # 2200 / 1.1, as the tooltip shows
        self.assertEqual(simulate(c, 15_000, ALWAYS).attacks[0], 7)


class Rolls(unittest.TestCase):
    def test_crit_and_miss(self) -> None:
        c = compile_profile(profile([{"ref": "club", **atk(acc=0.8, crit=0.4)}]))
        self.assertEqual(simulate(c, 15_000, ScriptedRolls((), True)).total(), 7 * 200.0)
        self.assertEqual(sum(simulate(c, 15_000, ScriptedRolls((), False)).burn.damage), 0.0)   # every proc roll fails
        r = simulate(c, 15_000, ScriptedRolls((True, False, False), True))               # hit no-crit, miss, then crits
        self.assertEqual((r.hits, r.crits, r.total()), ([6], [5], 100.0 + 5 * 200.0))

    def test_self_haste_and_damage_ramp(self) -> None:
        # Spear: +6% haste per hit, so more than the 7 attacks a fixed 2 s cooldown gives in 15 s.
        r = simulate(compile_profile(profile([{"ref": "spear", **atk()}])), 15_000, ALWAYS)
        self.assertEqual(r.attacks, [9])
        # Longsword: each hit (50% roll, here always) adds 0.1 x ATK to its later hits: 100, 200, ... over 7 hits.
        c = compile_profile(profile([{"ref": "longsword", **atk()}], stats={"atk": 1000.0}))
        self.assertEqual(simulate(c, 15_000, ALWAYS).direct, [sum(100.0 * k for k in range(1, 8))])

    def test_weapon_hits_take_all_dmg_and_the_boss_bonus(self) -> None:
        # 100 x (1 + All DMG 0.08) x (1 + boss 0.07), on each of the 7 hits a 2 s club lands in 15 s.
        p = profile([{"ref": "club", **atk()}], stats={"all_dmg_increase": 0.08, "final_dmg_bosses": 0.07})
        on = replace(PLAIN, boss_bonus_on_weapons=True, all_dmg_on_weapons=True)
        self.assertAlmostEqual(simulate(compile_profile(p, on), 15_000, ALWAYS).direct[0], 7 * 100 * 1.08 * 1.07)
        self.assertAlmostEqual(simulate(compile_profile(p), 15_000, ALWAYS).direct[0], 700.0)

    def test_seed_reproducible_and_replayable(self) -> None:
        c = compile_profile(load_profile(ROOT / "profiles" / "sigma.toml"))
        s = SeededRolls(7)
        a = simulate(c, 15_000, s)
        self.assertEqual(a.direct, simulate(c, 15_000, SeededRolls(7)).direct)
        b = simulate(c, 15_000, ScriptedRolls(tuple(s.log)))
        self.assertEqual((a.direct, a.burn.inflicted), (b.direct, b.burn.inflicted))

    def test_exact_matches_analytic_and_monte_carlo(self) -> None:
        c = compile_profile(profile([{"ref": "club", **atk(cd=4.0, acc=0.8, crit=0.4)}]))
        e = evaluate.exact(c, 15_000)
        want = 3 * expected_hit(100.0, 0.8, 0.4)
        self.assertEqual((e.leaves, e.minimum, e.maximum), (27, 0.0, 600.0))
        self.assertAlmostEqual(e.mean, want)
        mc = evaluate.monte_carlo(c, 15_000, 20_000, seed=1)
        self.assertLess(abs(mc.mean - want), 4 * mc.stderr)
        self.assertIsNone(evaluate.exact(c, 15_000, max_leaves=5))


class Burn(unittest.TestCase):
    def pf(self, **mech: object):
        p = profile([{"ref": "primal_flame", "grade": "legendary", **atk(), "skill": {"damage": 0, "cooldown": 8.0}},
                     {"ref": "archmages_ring", "grade": "rare", **atk(cd=5.0)}])
        return with_mechanics(compile_profile(p), **{"burn_proc_chance": 0.0, **mech})

    def test_inflict_is_not_damage(self) -> None:
        r = simulate(self.pf(), 15_000, ALWAYS)
        # 7 basic hits x 1.5, 2 ring hits x 4.5, 2 reactions x 1.5 to the ring's inflictions
        self.assertEqual(r.burn.inflicted[:2], [7 * 1.5 + 2 * 1.5, 9.0])
        self.assertEqual(r.burn.activations[0], 9)                                       # one skill hit at 8s
        self.assertFalse(r.burn_known)
        self.assertEqual(r.total(), 9 * 100.0)                                           # direct only

    def test_activation_formula_is_opt_in(self) -> None:
        r = simulate(self.pf(burn_damage_per_stack=10.0), 15_000, ALWAYS)
        # at 8000 ms: pf hits at 2,4,6,8 s and the ring at 5 s. Skill (phase 3) resolves before the 8 s attack (phase 4).
        stacks = 3 * 1.5 + 4.5 + 1.5
        self.assertEqual(r.burn.damage[0], 9 * stacks * 10.0)
        self.assertEqual(r.total(), 900.0 + 9 * stacks * 10.0)

    def test_consume_and_tick(self) -> None:
        r = simulate(self.pf(burn_damage_per_stack=1.0, burn_activation_consumes=True), 15_000, ALWAYS)
        self.assertEqual(r.burn.damage[0], 10.5)                                         # first activation takes all
        r = simulate(self.pf(burn_tick_ms=5000), 15_000, ALWAYS)
        self.assertEqual(r.burn.activations[-1], 2)                                      # 5 s and 10 s

    def test_reactions_do_not_recurse(self) -> None:
        pf = {"ref": "primal_flame", "grade": "legendary", **atk(), "skill": {"damage": 0, "cooldown": 99.0}}
        p = profile([pf, pf])
        r = simulate(with_mechanics(compile_profile(p), burn_reaction_includes_self=True, burn_proc_chance=0.0), 15_000, ALWAYS)
        self.assertEqual(sum(r.burn.inflicted), 14 * 1.5 * 3)                            # each hit: own + 2 reactions

    def test_gloves_proc_scope(self) -> None:
        items = {"C1": {"ref": "club", **atk()}, "RG": {"ref": "garnet_ring", "grade": "legendary", **atk(cd=3.0)},
                 "GL": {"ref": "gloves_of_plague", "grade": "rare"}}
        c = with_mechanics(compile_profile(profile(items, bag="C1 RG GL\nC1 .. ..")), burn_proc_chance=0.0)
        # the linked ring runs 10% faster (3 s -> 2.73 s): 5 hits, each +4.5 then the gloves add 2. Rare gloves do not reach the club.
        self.assertEqual(simulate(c, 15_000, ALWAYS).burn.inflicted[2], 2.0 * 5)
        # with every weapon in scope the club is hasted too (1.82 s): 7 of its 8 hits land after the first burn
        every = simulate(with_mechanics(c, weapon_hit_scope="all"), 15_000, ALWAYS)
        self.assertEqual(every.burn.inflicted[2], 2.0 * (5 + 7))
        # without placements the scope falls back to every weapon
        loose = compile_profile(profile(items))
        self.assertEqual(loose.mech.weapon_hit_scope, "all")

    def test_gloves_infliction_can_proc_burn(self) -> None:
        p = profile({"RG": {"ref": "garnet_ring", "grade": "epic", **atk(cd=3.0)},
                     "GL": {"ref": "gloves_of_plague", "grade": "epic"}}, bag="RG GL ..\n.. .. ..")
        c = with_mechanics(compile_profile(p), burn_damage_per_stack=1.0)
        r = simulate(c, 15_000, ALWAYS)
        # each of the 5 ring hits (2.73 s apart): +4.5, gloves +2 and their own proc on the new total, then the ring's proc
        self.assertEqual(r.burn.damage[1], sum(6.5 * k for k in range(1, 6)))
        self.assertEqual(sum(simulate(with_mechanics(c, debuff_infliction_procs_burn=False), 15_000, ALWAYS).burn.damage[1:]), 0.0)

    def test_enemy_hp_condition(self) -> None:
        p = profile([{"ref": "garnet_ring", "grade": "legendary", **atk(cd=3.0)}, {"ref": "gloves_of_plague", "grade": "legendary"}])
        c = with_mechanics(compile_profile(p), burn_damage_per_stack=1.0, burn_tick_ms=6500, burn_proc_chance=0.0)
        r = simulate(c, 15_000, ALWAYS, enemy_hp=420.0)
        # 6.5 s: enemy at 220 of 420, above half: 13 stacks x 1.25 (ring's start bonus) -> 203.75 left
        # 13 s: two more ring hits leave 3.75, at or below half: 26 stacks x 2.25 kills
        self.assertAlmostEqual(r.burn.damage[-1], 13 * 1.25 + 26 * 2.25)
        self.assertEqual((r.ended_by, r.end_ms), ("enemy_dead", 13_000))
        boss = simulate(c, 15_000, ALWAYS, enemy_hp=420.0, enemy_dies=False)
        self.assertEqual(boss.ended_by, "time")
        self.assertEqual(simulate(c, 15_000, ALWAYS).burn.damage[-1], (13 + 26) * 1.25)   # no enemy HP: never applies

    def test_player_hp_condition_is_strict(self) -> None:
        p = profile([{"ref": "garnet_ring", "grade": "epic", **atk(cd=3.0)}],
                    blessings={"dmg_when_hp_le_50": 80}, stats={"hp": 100.0, "burn_dmg_increase": 0.5})
        c = compile_profile(p, hp_curve=((0, 50.0), (7000, 49.0)))
        c = with_mechanics(c, burn_damage_per_stack=1.0, burn_tick_ms=6500, burn_proc_chance=0.0)
        # 6.5 s: HP exactly half, blessing off. 13 s: below half, +0.80 adds to the static +0.50.
        self.assertAlmostEqual(simulate(c, 15_000, ALWAYS).burn.damage[-1], 9 * 1.5 + 18 * 2.3)

    def test_burn_crit_ramp(self) -> None:
        p = profile([{"ref": "archmages_ring", "grade": "legendary", **atk()}])
        c = with_mechanics(compile_profile(p), burn_damage_per_stack=1.0)
        # 7 hits, each +4.5 stacks then a proc. Crit rate 0, 3%, 6%...: with every roll succeeding, all but the first crit.
        self.assertAlmostEqual(simulate(c, 15_000, ALWAYS).burn.damage[0], 4.5 * (1 + 2 * sum(range(2, 8))))
        flat = with_mechanics(c, burn_crit_accumulates=False)
        self.assertAlmostEqual(simulate(flat, 15_000, ALWAYS).burn.damage[0], 4.5 * 2 * sum(range(1, 8)))

    def test_proc_on_hit(self) -> None:
        # Burn tooltip: "When hit, 50% chance to take DMG", proportional to stacks.
        p = profile([{"ref": "garnet_ring", "grade": "legendary", **atk()}, {"ref": "club", **atk(cd=7.0)}])
        c = with_mechanics(compile_profile(p), burn_damage_per_stack=10.0)
        r = simulate(c, 15_000, ALWAYS)
        # ring hits at 2..14 s: +4.5 stacks, then the proc sees the new total; bonus 0.25 from the ring
        self.assertEqual(r.burn.damage[0], 10.0 * 1.25 * 4.5 * sum(range(1, 8)))
        # the club has no burn effect but its hits proc too: at 7 s (3 ring hits) and at 14 s, where it was
        # queued before the ring's 14 s attack and so resolves first (6 ring hits)
        self.assertEqual(r.burn.damage[1], 10.0 * 1.25 * 4.5 * (3 + 6))
        self.assertEqual(sum(simulate(c, 15_000, ScriptedRolls((), False)).burn.damage), 0.0)   # every proc roll fails
        # no burn on the enemy: no roll is spent on the proc
        solo = ScriptedRolls((), True)
        simulate(compile_profile(profile([{"ref": "club", **atk(acc=0.5)}])), 15_000, solo)
        self.assertEqual(len(solo.probs), 7)


    def test_profile_stats_feed_burn(self) -> None:
        from raid_sim.mechanics import Mechanics
        p = profile([], stats={"atk": 100.0, "burn_dmg_increase": 0.38, "burn_inflict_increase": 0.5})
        c = compile_profile(p)
        self.assertAlmostEqual(c.mech.burn_damage_per_stack, 10.0)                        # 10% of ATK
        self.assertEqual((c.mech.debuff_inflict_multiplier, c.burn_dmg), (1.5, 0.38))
        c = compile_profile(p, Mechanics(burn_damage_per_stack=5.0, debuff_inflict_multiplier=1.0))
        self.assertEqual((c.mech.burn_damage_per_stack, c.mech.debuff_inflict_multiplier), (5.0, 1.0))
        self.assertIsNone(compile_profile(profile([])).mech.burn_damage_per_stack)       # no ATK: burn not computed

    def test_formula_reproduces_tooltip_readings(self) -> None:
        """Regression against the game: in-fight Burn tooltip values for Sigma's setup."""
        with open(ROOT / "observations" / "2026-12-16-deep-cavern-burn-tooltips.toml", "rb") as f:
            obs = tomllib.load(f)
        sigma = load_profile(ROOT / "profiles" / "sigma.toml")
        base = compile_profile(sigma, Mechanics()).mech.burn_damage_per_stack   # boss factor included
        fx = {e.id: e.amount for p in sigma.items for e in p.effects}
        blessing = {e.id: e.amount for e in sigma.passives}["dmg_when_hp_le_50"]
        self.assertEqual((fx["start_burn_dmg"], fx["enemy_hp50_burn"], blessing), (0.25, 1.0, 0.8))
        for _, stacks, shown, player_hp, _, enemy_half in obs["readings"]:
            bonus = sigma.burn_dmg + fx["start_burn_dmg"] + blessing * (player_hp < sigma.hp / 2) + fx["enemy_hp50_burn"] * enemy_half
            self.assertAlmostEqual(status.hit_damage(stacks, base, bonus) / shown, 1.0, delta=1e-3)


class Tooltips(unittest.TestCase):
    def test_computed_tooltips_match_the_game(self) -> None:
        """Regression against the game: damage, cooldown, accuracy and crit of every item in Sigma's bag."""
        with open(ROOT / "observations" / "2026-12-16-sigma-bag-tooltips.toml", "rb") as f:
            obs = tomllib.load(f)
        c = compile_profile(load_profile(ROOT / "profiles" / "sigma.toml"))
        shown = dict(zip((it.uid for it in c.items), bag_view_cooldowns(c)))
        by = {it.uid: it for it in c.items}
        tip = {p.uid: p.attack.accuracy for p in load_profile(ROOT / "profiles" / "sigma.toml").items if p.attack}
        for code, (dmg, cd, acc, crit) in obs["tooltips"].items():
            self.assertAlmostEqual(by[code].damage / dmg, 1.0, delta=3e-3, msg=code)     # ATK is known to 3 digits
            self.assertEqual(round(shown[code] / 1000, 1), cd, msg=code)
            self.assertEqual((by[code].crit_chance, tip[code]), (crit, acc), msg=code)
            self.assertAlmostEqual(by[code].accuracy, acc - 0.06, msg=code)        # in fight: Darkan's -6 points
        for code, (dmg, cd) in obs["skills"].items():
            self.assertAlmostEqual(by[code].skill_damage / dmg, 1.0, delta=3e-3)
            self.assertEqual(by[code].skill_cooldown_ms, cd * 1000)

    def test_stash_weapons_match_the_game(self) -> None:
        with open(ROOT / "observations" / "2026-12-16-sigma-stash-tooltips.toml", "rb") as f:
            obs = tomllib.load(f)["tooltips"]
        stats = {"atk": 3.19e6, "attack_dmg_increase": 0.03, "crit_rate": 0.40}                     # Sigma's stat sheet
        c = compile_profile(parse_profile({"name": "t", "backpack": "wizard_backpack", "items": {k: k for k in obs}, "stats": stats}, GAME))
        for it in c.items:
            dmg, cd, acc, crit = obs[it.uid]
            self.assertAlmostEqual(it.damage / dmg, 1.0, delta=3e-3, msg=it.uid)
            self.assertEqual((it.cooldown_ms, it.accuracy, it.crit_chance), (cd * 1000, acc, crit), msg=it.uid)
        self.assertEqual(len(GAME.items), 67)

    def test_every_shape_is_connected_and_clear_of_its_slots(self) -> None:
        for it in GAME.items.values():
            if not it.shape:
                continue
            cells = {tuple(c) for c in it.shape}
            seen, todo = set(), [next(iter(cells))]
            while todo:
                x, y = todo.pop()
                if (x, y) in seen:
                    continue
                seen.add((x, y))
                todo += [n for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)) if n in cells]
            self.assertEqual(seen, cells, msg=it.id)
            for grade, slot_cells in it.slots:
                self.assertFalse(cells & {tuple(c) for c in slot_cells}, msg=it.id)

    def test_recorded_events_add_up_to_the_totals(self) -> None:
        c = compile_profile(load_profile(ROOT / "profiles" / "sigma.toml"), Mechanics(), ())
        r = simulate(c, 15_000, SeededRolls(3), record=True)
        assert r.events is not None
        self.assertAlmostEqual(sum(e[3] for e in r.events) / r.total(), 1.0, delta=1e-9)
        self.assertEqual([e[0] for e in r.events], sorted(e[0] for e in r.events))
        self.assertEqual(r.events[-1][4], r.burn.stacks)
        self.assertIsNone(simulate(c, 15_000, SeededRolls(3)).events)

    def test_fight_figure_is_written(self) -> None:
        try:
            import matplotlib  # noqa: F401
        except ImportError:
            self.skipTest("matplotlib not installed")
        import tempfile
        from raid_sim import plot
        c = compile_profile(load_profile(ROOT / "profiles" / "sigma.toml"), Mechanics(), ())
        runs = [simulate(c, 15_000, SeededRolls(k), record=True) for k in range(5)]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "f.png"
            rep = plot.fight(runs, out)
            mean = sum(r.total() for r in runs) / len(runs)
            self.assertEqual(rep, min(range(5), key=lambda i: abs(runs[i].total() - mean)))
            self.assertEqual(out.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_thin_only_font_is_skipped(self) -> None:
        try:
            from matplotlib import font_manager
        except ImportError:
            self.skipTest("matplotlib not installed")
        from types import SimpleNamespace
        from unittest import mock
        from raid_sim import plot
        fake = [SimpleNamespace(name="Noto Sans CJK JP", weight=100),            # a lone thin face
                SimpleNamespace(name="Source Sans 3", weight="normal"), SimpleNamespace(name="Source Sans 3", weight=700)]
        with mock.patch.object(font_manager.fontManager, "ttflist", fake):
            self.assertEqual(plot._usable_font(), "Source Sans 3")
        with mock.patch.object(font_manager.fontManager, "ttflist", fake[:1]):
            self.assertEqual(plot._usable_font(), "DejaVu Sans")

    def test_overrides_and_missing_atk(self) -> None:
        c = compile_profile(profile([{"ref": "club", "damage": 7.0, "cooldown": 1.0}], stats={"crit_rate": 0.2}))
        self.assertEqual((c.items[0].damage, c.items[0].cooldown_ms, c.items[0].accuracy, c.items[0].crit_chance), (7.0, 1000, 0.80, 0.2))
        with self.assertRaises(ValueError):
            profile(["club"])                                                             # no ATK to compute from
        ring = compile_profile(profile([{"ref": "garnet_ring", "grade": "mythic"}, {"ref": "garnet_ring", "grade": "legendary"}],
                                       stats={"atk": 100.0, "attack_dmg_increase": 0.5}))
        self.assertEqual([(i.damage, i.cooldown_ms) for i in ring.items], [(150.0, 4500), (150.0, 6000)])   # mythic: -1.5 s


class Fight(unittest.TestCase):
    def test_observed_hp_curve_loads(self) -> None:
        curve = load_hp_curve(ROOT / "observations" / "2026-12-16-sigma-raid.toml")
        self.assertEqual(curve[0], (0, 12.21e6))
        self.assertEqual(curve[5], (5190, 6.10e6))                            # 50% of the post-trade HP


if __name__ == "__main__":
    unittest.main()
