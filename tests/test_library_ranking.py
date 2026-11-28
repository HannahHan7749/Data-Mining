"""A merged library must have its own explainable topic order."""
import unittest
from unittest.mock import patch

from backend.library_ranking import rank_library


class LibraryRankingTests(unittest.TestCase):
    def test_topic_match_ranks_above_first_collected_other_query(self):
        graph = {"lookup": {"reinforcement learning": {"id": "rl"}},
                 "children": {"rl": {"pomdp"}}}
        papers = [
            {"paper_id": "first", "title": "UAV path planning via POMDP", "abstract": "Route planning",
             "concept_ids": ["pomdp"]},
            {"paper_id": "later", "title": "Deep reinforcement learning", "abstract": "Learning control",
             "concept_ids": ["rl"]},
        ]
        with patch("backend.library_ranking.domain_graph", return_value=graph):
            result = rank_library(papers, "example", "rl", "reinforcement learning")
        self.assertEqual([item["paper_id"] for item in result["items"]], ["later", "first"])
        self.assertGreater(result["items"][0]["title_similarity"], 0)
        self.assertEqual(result["items"][1]["concept_bonus"], 0.02)


if __name__ == "__main__":
    unittest.main()
