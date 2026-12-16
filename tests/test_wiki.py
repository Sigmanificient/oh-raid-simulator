"""Cross-checks between the engine's item data (in-game readings) and the community wiki table."""
import tomllib
import unittest
from pathlib import Path

from raid_sim.data import GRADES, load_game

ROOT = Path(__file__).resolve().parent.parent
WIKI = tomllib.loads((ROOT / "data" / "wiki" / "items.toml").read_text())
GAME = load_game()

FIELDS = {"name", "class", "grade", "tags", "damage", "cooldown", "accuracy", "effect",
          "footprint", "value", "recipes", "components"}
CLASSES = {"universal", "warrior", "ranger", "wizard", "pet"}

# Names that differ between the game data and the wiki.
ALIASES = {"Pile of Coins": "Pile of Gold"}

# (item id, field): (engine value, wiki value, why the engine keeps its value).
KNOWN_DIFFERENCES = {
    ("gladius", "accuracy"): (0.85, 0.90, "stash tooltip transcription; re-read in game"),
    ("greatsword", "accuracy"): (0.90, 0.85, "stash tooltip transcription; re-read in game"),
}


class WikiTable(unittest.TestCase):
    def test_schema(self):
        for key, it in WIKI.items():
            with self.subTest(key):
                self.assertLessEqual(set(it), FIELDS)
                self.assertIn(it["class"], CLASSES)
                self.assertIn(it["grade"], GRADES)
                self.assertTrue(it["footprint"])
                width = len(it["footprint"][0])
                for row in it["footprint"]:
                    self.assertEqual(len(row), width)
                    self.assertLessEqual(set(row), set("FS."))
                if "weapon" in it["tags"] and "spell" not in it["tags"]:
                    self.assertIn("cooldown", it)

    def test_names_unique(self):
        names = [it["name"] for it in WIKI.values()]
        self.assertEqual(len(names), len(set(names)))

    def test_game_items_agree(self):
        by_name = {it["name"]: it for it in WIKI.values()}
        compared = 0
        for iid, item in GAME.items.items():
            wiki = by_name.get(ALIASES.get(item.name, item.name))
            if wiki is None:
                continue
            compared += 1
            for field in ("damage", "cooldown", "accuracy"):
                ours, theirs = getattr(item, field), wiki.get(field)
                if ours is None or theirs is None:
                    continue
                with self.subTest(item=iid, field=field):
                    known = KNOWN_DIFFERENCES.get((iid, field))
                    if known:
                        self.assertEqual((ours, theirs), known[:2])
                    else:
                        self.assertAlmostEqual(ours, theirs)
            if item.shape is not None:
                with self.subTest(item=iid, field="shape"):
                    self.assertEqual(len(item.shape), sum(r.count("F") for r in wiki["footprint"]))
        self.assertGreater(compared, 50)


if __name__ == "__main__":
    unittest.main()
