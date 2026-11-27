"""Reading-list explanations reflect the score used at each selection step."""
import unittest

from algorithms.ranking import recommend_coverage


class CoverageExplanationTests(unittest.TestCase):
    def test_ranking_components_and_membership(self):
        papers = [
            {"paper_id": "a", "title": "Computer vision recognition", "abstract": "Image models.",
             "has_abstract": True, "concept_ids": ["vision", "recognition"]},
            {"paper_id": "b", "title": "Computer vision detection", "abstract": "Object detection.",
             "has_abstract": True, "concept_ids": ["vision", "detection"]},
            {"paper_id": "c", "title": "Missing abstract", "abstract": "",
             "has_abstract": False, "concept_ids": ["vision"]},
        ]
        result = recommend_coverage(papers, query="computer vision")
        self.assertEqual(len(result["items"]), 2)
        self.assertEqual([item["selection_rank"] for item in result["items"]], [1, 2])
        self.assertTrue({item["paper_id"] for item in result["items"]} <= {"a", "b"})
        for item in result["items"]:
            detail = item["selection"]
            expected = (0.65 * detail["relevance"] - 0.25 * detail["redundancy"]
                        + 0.10 * min(detail["new_concept_count"], 2))
            self.assertAlmostEqual(detail["selection_score"], expected, places=5)
            self.assertEqual(detail["new_concept_count"], len(detail["new_concept_ids"]))


if __name__ == "__main__":
    unittest.main()
