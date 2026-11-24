import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from graph import Graph
from search import identity, fuse, search


class FixtureClient:
    def fetch(self, query, page=1, size=10):
        if query == "unknown keyword":
            return [{"id": "x", "title": "X"}, {"id": "y", "title": "Y"}], "fixture"
        return [], "fixture"


class Tests(unittest.TestCase):
    def test_graph_provenance_and_budget(self):
        g = Graph()
        self.assertEqual(
            [e["term"] for e in g.plan("action spaces")["expansions"]],
            ["continuous state"],
        )
        self.assertNotIn(
            "continuous state",
            [e["term"] for e in g.plan("reinforcement learning")["expansions"]],
        )
        rl = g.plan("RL")
        full = g.plan("reinforcement learning")
        self.assertEqual(rl["search_query"], "reinforcement learning")
        self.assertEqual(rl["expansions"], full["expansions"])
        self.assertIn(
            "reinforcement learning (rl)",
            [a["source_label"] for a in rl["normalization"]["evidence"]],
        )
        self.assertTrue(any(a["term"] == "RL" for a in full["aliases"]))
        for q in g.config["demo_queries"]:
            p = g.plan(q)
            self.assertEqual(p["status"], "matched")
            self.assertLessEqual(len(p["expansions"]), 3)
            for e in p["expansions"]:
                self.assertTrue(e["evidence"])
                for t in e["evidence"]:
                    self.assertIn(t, g.data["edges"])
                    self.assertGreater(t["source_line"], 0)
                self.assertNotEqual(e["term"], "machine learning")

    def test_doi_dedup_and_distinct_editions(self):
        a = {"doi": "https://doi.org/ABC", "title": "same"}
        b = {"doi": "abc", "title": "same"}
        c = {"doi": "different", "title": "same"}
        self.assertEqual(identity(a), identity(b))
        self.assertNotEqual(identity(a), identity(c))
        self.assertEqual(len(fuse([("q", 1, [a, b, c])])), 2)

    def test_weight_and_repeat_hits(self):
        a = {"id": "A", "title": "A"}
        b = {"id": "B", "title": "B"}
        rows = fuse([("original", 1, [a, a]), ("child", 0.45, [b, a])])
        self.assertEqual(rows[0]["id"], "A")
        self.assertEqual(len(rows[0]["hits"]), 2)

    def test_unknown_preserves_original(self):
        r = search("unknown keyword", FixtureClient())
        self.assertEqual(r["plan"]["status"], "unmapped")
        self.assertEqual([p["id"] for p in r["enhanced"]], ["x", "y"])

    def test_empty_query(self):
        with self.assertRaises(ValueError):
            search("  ", FixtureClient())


if __name__ == "__main__":
    unittest.main()
