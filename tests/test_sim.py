"""Mechanics tests. Run: python -m unittest discover -s tests  (or pytest)."""
from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from raid_sim import evaluate
from raid_sim.combat import simulate
from raid_sim.compile import compile_build, validate_bag, with_mechanics
from raid_sim.damage import ScriptedRolls, SeededRolls, expected_hit
from raid_sim.data import DATA_DIR, Mechanics, load_build


def build_from(items: list[dict], mask: list[str] | None = None, capacity: int = 99, **top: object):
    raw = {"name": "t", "bag": {"name": "b", "supply_capacity": capacity, "mask": mask, "items": items}, **top}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(raw, f)
    return load_build(Path(f.name))


def atk(dmg: float = 100.0, cd: int = 2000, acc: float = 1.0, crit: float = 0.0) -> dict:
    return {"damage": dmg, "cooldown_ms": cd, "accuracy": acc, "crit_chance": crit}


ALWAYS = ScriptedRolls((), default=True)


class Bag(unittest.TestCase):
    MASK = ["###", "###"]

    def test_overlap_out_of_grid_and_supply(self) -> None:
        b = build_from([{"uid": "a", "def": "club", "x": 0, "y": 0}, {"uid": "b", "def": "club", "x": 0, "y": 1}], self.MASK)
        errs = validate_bag(b.bag)
        self.assertTrue(any("overlaps a" in e for e in errs))
        self.assertTrue(any("outside the bag" in e for e in errs))
        b = build_from([{"uid": "a", "def": "club", "x": 0, "y": 0}, {"uid": "b", "def": "club", "x": 1, "y": 0}], self.MASK, capacity=3)
        self.assertTrue(any("exceeds capacity" in e for e in validate_bag(b.bag)))
        with self.assertRaises(ValueError):
            compile_build(b)

    def test_rotation_and_adjacency(self) -> None:
        b = build_from([{"uid": "a", "def": "club", "x": 1, "y": 0, "rot": 90},     # occupies (1,0),(0,0)
                        {"uid": "g", "def": "gloves_of_plague", "x": 0, "y": 1},
                        {"uid": "r", "def": "garnet_ring", "x": 2, "y": 1, "attack": atk()}], self.MASK)
        self.assertEqual(validate_bag(b.bag), [])
        c = compile_build(b)
        self.assertEqual(c.neighbors[1], frozenset({0}))     # gloves touch the club only

    def test_fixtures_load(self) -> None:
        d = load_build(DATA_DIR / "darkan_raid.json")
        self.assertEqual(validate_bag(d.bag), [])
        self.assertEqual(sum(p.item.supply_cost or 0 for p in d.bag.items), 11)
        s = compile_build(load_build(DATA_DIR / "setup_1.json"))
        self.assertIsNone(s.neighbors)

    def test_unknown_fields_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_from([{"def": "club"}], mechanics={"crit_multiplyer": 3})


class Timing(unittest.TestCase):
    def one(self, cd: int, **mech: object):
        return with_mechanics(compile_build(build_from([{"def": "club", "attack": atk(cd=cd)}])), **mech)

    def test_cooldown_count(self) -> None:
        self.assertEqual(simulate(self.one(2000), 15_000, ALWAYS).attacks, [7])          # 2s..14s

    def test_boundary_at_limit(self) -> None:
        self.assertEqual(simulate(self.one(3000), 15_000, ALWAYS).attacks, [4])          # 15.000 excluded
        self.assertEqual(simulate(self.one(3000, end_inclusive=True), 15_000, ALWAYS).attacks, [5])

    def test_zero_duration(self) -> None:
        self.assertEqual(simulate(self.one(2000, first_attack_fraction=0.0), 0, ALWAYS).attacks, [0])
        self.assertEqual(simulate(self.one(2000, first_attack_fraction=0.0, end_inclusive=True), 0, ALWAYS).attacks, [1])

    def test_early_death(self) -> None:
        r = simulate(self.one(2000), 30_000, ALWAYS, enemy_hp=250.0)
        self.assertEqual((r.ended_by, r.end_ms, r.attacks), ("enemy_dead", 6000, [3]))

    def test_haste(self) -> None:
        b = build_from([{"uid": "c", "def": "club", "attack": atk(cd=2200)}, {"uid": "g", "def": "gloves_of_plague"}])
        c = with_mechanics(compile_build(b), apply_haste=True)
        self.assertEqual(simulate(c, 15_000, ALWAYS).attacks[0], 7)                       # 2200/1.1 = 2000
        self.assertEqual(simulate(with_mechanics(c, apply_haste=False), 15_000, ALWAYS).attacks[0], 6)


class Rolls(unittest.TestCase):
    def test_crit_and_miss(self) -> None:
        c = compile_build(build_from([{"def": "club", "attack": atk(acc=0.8, crit=0.4)}]))
        self.assertEqual(simulate(c, 15_000, ScriptedRolls((), True)).total(), 7 * 200.0)
        self.assertEqual(simulate(c, 15_000, ScriptedRolls((), False)).total(), 0.0)
        r = simulate(c, 15_000, ScriptedRolls((True, False, False), True))               # hit no-crit, miss, then crits
        self.assertEqual((r.hits, r.crits, r.total()), ([6], [5], 100.0 + 5 * 200.0))

    def test_seed_reproducible_and_replayable(self) -> None:
        c = compile_build(load_build(DATA_DIR / "darkan_raid.json"))
        s = SeededRolls(7)
        a = simulate(c, 15_000, s)
        self.assertEqual(a.direct, simulate(c, 15_000, SeededRolls(7)).direct)
        b = simulate(c, 15_000, ScriptedRolls(tuple(s.log)))
        self.assertEqual((a.direct, a.burn.inflicted), (b.direct, b.burn.inflicted))

    def test_exact_matches_analytic_and_monte_carlo(self) -> None:
        c = compile_build(build_from([{"def": "club", "attack": atk(cd=4000, acc=0.8, crit=0.4)}]))
        e = evaluate.exact(c, 15_000)
        want = 3 * expected_hit(100.0, 0.8, 0.4)
        self.assertEqual((e.leaves, e.minimum, e.maximum), (27, 0.0, 600.0))
        self.assertAlmostEqual(e.mean, want)
        mc = evaluate.monte_carlo(c, 15_000, 20_000, seed=1)
        self.assertLess(abs(mc.mean - want), 4 * mc.stderr)
        self.assertIsNone(evaluate.exact(c, 15_000, max_leaves=5))


class Burn(unittest.TestCase):
    def pf(self, **mech: object):
        b = build_from([{"uid": "pf", "def": "primal_flame", "attack": atk(cd=2000), "skill": {"damage": 0, "cooldown_ms": 8000}},
                        {"uid": "ring", "def": "archmages_ring", "attack": atk(cd=5000)}])
        return with_mechanics(compile_build(b), **mech)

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
        b = build_from([{"uid": "a", "def": "primal_flame", "attack": atk()}, {"uid": "b", "def": "primal_flame", "attack": atk()}])
        r = simulate(with_mechanics(compile_build(b), burn_reaction_includes_self=True), 15_000, ALWAYS)
        self.assertEqual(sum(r.burn.inflicted), 14 * 1.5 * 3)                            # each hit: own + 2 reactions

    def test_gloves_proc_scope_and_condition(self) -> None:
        items = [{"uid": "c", "def": "club", "x": 0, "y": 0, "attack": atk()},
                 {"uid": "r", "def": "garnet_ring", "x": 2, "y": 0, "attack": atk(cd=3000)},
                 {"uid": "g", "def": "gloves_of_plague", "x": 2, "y": 1}]
        b = build_from(items, ["###", "###"], scripted_player_hp=[[0, 100], [7000, 50]])
        c = with_mechanics(compile_build(b), burn_damage_per_stack=1.0, burn_tick_ms=6500)
        r = simulate(c, 15_000, ALWAYS)
        # club hits before any burn exists do nothing; ring hits at 3,6,9,12 s inflict 4.5 then gloves add 2
        self.assertEqual(r.burn.inflicted[2], 2.0 * (4 + 6))                             # 4 ring hits + club hits at 4..14 s
        adj = simulate(with_mechanics(c, weapon_hit_scope="adjacent"), 15_000, ALWAYS)
        self.assertEqual(adj.burn.inflicted[2], 2.0 * 4)                                 # the club is not adjacent
        # tick at 6.5 s: bonus 0.25 (ring). tick at 13 s: HP <= 50% adds 1.0.
        s1, s2 = 2 * 4.5 + 2 * (2 + 2), 4 * 4.5 + 2 * (4 + 5)
        self.assertAlmostEqual(r.burn.damage[-1], s1 * 1.25 + s2 * 2.25)


if __name__ == "__main__":
    unittest.main()
