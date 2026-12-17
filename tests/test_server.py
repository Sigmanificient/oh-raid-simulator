"""API tests. Skipped when FastAPI is not installed (the engine itself does not need it)."""
from __future__ import annotations

import unittest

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
        self.assertIn("skyl", g["profiles"])
        self.assertEqual(set(g["rulesets"]), {"tooltip", "fitted"})

    def test_simulate_bundled_profile(self) -> None:
        raw = self.c.get("/api/profiles/skyl").json()
        r = self.c.post("/api/simulate", json={"profile": raw, "runs": 5, "seed": 3})
        self.assertEqual(r.status_code, 200, r.text)
        j = r.json()
        self.assertEqual((j["runs"], len(j["totals"]), len(j["curve"]["runs"])), (5, 5, 5))
        self.assertEqual(len(j["curve"]["t"]), 61)                                      # 0..15 s every 250 ms
        self.assertTrue(j["min"] <= j["mean"] <= j["max"])
        self.assertTrue(j["image"].startswith("data:image/png;base64,"))
        self.assertEqual(j["supply"], {"used": 10, "cap": 10})
        # same seed, same numbers; the fitted rule set procs less
        again = self.c.post("/api/simulate", json={"profile": raw, "runs": 5, "seed": 3}).json()
        self.assertEqual(again["totals"], j["totals"])
        fitted = self.c.post("/api/simulate", json={"profile": raw, "runs": 5, "seed": 3, "ruleset": "fitted"}).json()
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


if __name__ == "__main__":
    unittest.main()
