"""Offline ablations must exercise the topic-aware production strategy."""
import unittest
from unittest.mock import patch

from experiments.run import coverage_experiment


TREE = {"root": "root", "nodes": [
    {"id": "root", "label": "data mining", "children": ["a", "b"]},
    {"id": "a", "label": "clustering", "children": []},
    {"id": "b", "label": "classification", "children": []},
]}


class CoverageExperimentTests(unittest.TestCase):
    def test_root_branch_ablation_and_leaf_scope(self):
        papers = [{"paper_id": uri, "title": label, "abstract": "Data mining methods",
                   "has_abstract": True, "concept_ids": [uri]}
                  for uri, label in [("a", "clustering"), ("b", "classification")]]
        with patch("experiments.run.topic_tree", return_value=TREE), \
             patch("backend.topic_scope.topic_tree", return_value=TREE):
            root = coverage_experiment(papers, "data_mining", queries=[""])
            leaf = coverage_experiment(papers, "data_mining", topic_id="a", queries=[""])
        self.assertIn("no_branch", {row["variant"] for row in root})
        self.assertTrue(all(row["available_branch_count"] == 2 for row in root))
        self.assertTrue(all(row["strategy"] == "relevance" and row["pool_size"] == 1 for row in leaf))
        self.assertTrue(all(row["top_ids"] == '["a"]' for row in leaf))


if __name__ == "__main__":
    unittest.main()
