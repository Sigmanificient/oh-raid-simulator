"""API tests. Skipped when FastAPI is not installed (the engine itself does not need it)."""
from __future__ import annotations

import os
import tempfile
import unittest

_TMP = tempfile.TemporaryDirectory()
os.environ["OH_DB"] = os.path.join(_TMP.name, "test.sqlite3")      # before the server module opens its store

try:
    from fastapi.testclient import TestClient

    from raid_sim.server import app
except ImportError:                                     # pragma: no cover
    app = None


@unittest.skipIf(app is None, "fastapi / httpx not installed")
class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.c = TestClient(app)

    def test_catalog(self) -> None:
        g = self.c.get("/api/game").json()
        self.assertIn("darkan", g["heroes"])
        self.assertEqual(g["items"]["primal_flame"]["shape"], [[0, 0], [0, 1], [0, 2]])
        self.assertTrue(g["items"]["primal_flame"]["gear"])
        self.assertIn("skyl", [p["id"] for p in g["profiles"]])
        self.assertEqual(set(g["rulesets"]), {"tooltip", "measured", "best_fit"})

    def test_simulate_bundled_profile(self) -> None:
        raw = self.c.get("/api/profiles/skyl").json()
        r = self.c.post("/api/simulate", json={"profile": raw, "runs": 5, "seed": 3})
        self.assertEqual(r.status_code, 200, r.text)
        j = r.json()
        self.assertEqual((j["runs"], len(j["totals"]), len(j["curve"]["runs"])), (5, 5, 5))
        self.assertEqual(len(j["curve"]["t"]), 61)                                      # 0..15 s every 250 ms
        self.assertTrue(j["min"] <= j["mean"] <= j["max"])
        self.assertEqual(len(j["curve"]["stacks"]), len(j["curve"]["t"]))
        self.assertTrue(any(k in ("hit", "crit") for it in j["timeline"]["items"] for _t, k in it["fired"]))
        self.assertEqual(j["supply"], {"used": 10, "cap": 10})
        # same seed, same numbers; the measured rule set procs less
        again = self.c.post("/api/simulate", json={"profile": raw, "runs": 5, "seed": 3}).json()
        self.assertEqual(again["totals"], j["totals"])
        fitted = self.c.post("/api/simulate", json={"profile": raw, "runs": 5, "seed": 3, "ruleset": "measured"}).json()
        self.assertLess(fitted["mean"], j["mean"])

    def test_errors_are_readable(self) -> None:
        raw = self.c.get("/api/profiles/skyl").json()
        raw["items"]["ZZ"] = "no_such_item"
        r = self.c.post("/api/simulate", json={"profile": raw})
        self.assertEqual(r.status_code, 422)
        self.assertIn("no_such_item", r.json()["detail"])
        self.assertEqual(self.c.post("/api/simulate", json={"profile": raw, "runs": 100000}).status_code, 422)
        self.assertEqual(self.c.get("/api/profiles/..%2Fflake").status_code, 404)
        self.assertEqual(self.c.get("/api/sprite/item/primal_flame").status_code, 404)  # no Fan Kit in the test run

    def test_fan_kit_names(self) -> None:
        from pathlib import Path

        from raid_sim import server
        root = Path(_TMP.name) / "kit"
        for rel in ("Assets/03_Item/Warrior/T_Item_Warrior_2Uncommon_LongSword.png", "Assets/03_Item/Warrior/T_Item_Warrior_3Rare_AssultSpear.png",
                    "Assets/03_Item/Neutral/T_Item_Neutral_Common_HPPotion.png", "Assets/03_Item/Neutral/T_Item_Neutral_Common_HPPotion_90.png",
                    "Assets/03_Item/Monster/X/T_Item_Monster_X_Tool_Club_1.png", "Assets/02_Pet/Small/T_Pet_Siren_Small.png",
                    "Assets/02_Pet/Large/T_Pet_Siren_Large.png", "Assets/01_Character/Job/JobIcon/T_Char_Warrior_501_Icon.png"):
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).touch()
        idx = server._sprite_index(root)
        self.assertEqual(sorted(idx["item"]), ["assultspear", "hppotion", "longsword"])           # no monster items, no rotations
        self.assertEqual(idx["item"]["hppotion"].name, "T_Item_Neutral_Common_HPPotion.png")
        self.assertEqual((list(idx["pet"]), list(idx["hero"])), (["siren"], ["warrior501"]))
        old, server.SPRITES = server.SPRITES, idx
        try:
            self.assertEqual(server._sprite("item", "assault_spear").name, "T_Item_Warrior_3Rare_AssultSpear.png")   # alias
            self.assertEqual(server._sprite("pet", "seiren").parent.name, "Small")
            self.assertIsNotNone(server._sprite("hero", "darkan"))
            self.assertIsNone(server._sprite("item", "garnet_ring"))
        finally:
            server.SPRITES = old

    def test_profiles_live_in_the_database(self) -> None:
        from raid_sim.server import PROFILES_DIR, STORE
        raw = self.c.get("/api/profiles/skyl").json()
        self.assertEqual(raw["name"], "Skyl")
        # save under a new name, read it back, replace it, delete it
        mine = {**raw, "name": "My Test Build"}
        self.assertEqual(self.c.post("/api/profiles", json=mine).json(), {"id": "my-test-build", "name": "My Test Build"})
        mine["stats"] = {**mine["stats"], "atk": 5e6}
        self.c.post("/api/profiles", json=mine)
        self.assertEqual(self.c.get("/api/profiles/my-test-build").json()["stats"]["atk"], 5e6)
        self.assertEqual(sum(p["id"] == "my-test-build" for p in self.c.get("/api/profiles").json()), 1)
        # a profile the simulator cannot read is refused
        self.assertEqual(self.c.post("/api/profiles", json={**mine, "backpack": "nope"}).status_code, 422)
        self.assertEqual(self.c.post("/api/profiles", json={**mine, "name": "??"}).status_code, 422)
        self.assertEqual(self.c.delete("/api/profiles/my-test-build").json(), {"deleted": True})
        self.assertEqual(self.c.delete("/api/profiles/my-test-build").status_code, 404)
        # bundled files are imported once: an edited or deleted one is left alone on the next start
        edited = {**raw, "stats": {**raw["stats"], "atk": 1.0}}
        self.c.post("/api/profiles", json=edited)
        self.c.delete("/api/profiles/basil")
        self.assertEqual(STORE.import_bundled(PROFILES_DIR), [])
        self.assertEqual(self.c.get("/api/profiles/skyl").json()["stats"]["atk"], 1.0)
        self.assertEqual(self.c.get("/api/profiles/basil").status_code, 404)
        self.c.post("/api/profiles", json=raw)


if __name__ == "__main__":
    unittest.main()
