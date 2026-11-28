"""A selected CSO topic controls both its visible pool and reading path."""
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from algorithms.ranking import recommend_coverage
from backend.topic_scope import child_groups, scoped_papers
from backend.server import Handler


TREE = {"root": "robot", "nodes": [
    {"id": "robot", "label": "robot", "children": ["walking", "flying"]},
    {"id": "walking", "label": "walking robot", "children": []},
    {"id": "flying", "label": "flying robot", "children": []},
]}


class TopicScopeTests(unittest.TestCase):
    def test_diverse_guide_rejects_weak_keyword_overlap_even_with_branch_bonus(self):
        papers = [
            {"paper_id": "strong", "title": "Robot gait control", "abstract": "Robot gait control",
             "has_abstract": True, "concept_ids": ["gait"]},
            {"paper_id": "weak", "title": "Quantum cryptography", "abstract": "robot",
             "has_abstract": True, "concept_ids": ["other"]},
        ]
        result = recommend_coverage(papers, query="robot gait", strategy="diverse",
                                    groups_by_paper={"strong": ["gait"], "weak": ["other"]})
        self.assertEqual([item["paper_id"] for item in result["items"]], ["strong"])

    def test_leaf_keeps_papers_fetched_by_topic_even_without_title_phrase(self):
        papers = [
            {"paper_id": "a", "title": "Locomotion control", "concept_ids": [],
             "retrieval_hits": [{"query": "walking robot", "page": 1, "rank": 1}]},
            {"paper_id": "b", "title": "Aerial navigation", "concept_ids": ["flying"]},
        ]
        with patch("backend.topic_scope.topic_tree", return_value=TREE):
            selected, node, scope = scoped_papers(papers, "test", "walking")
            groups = child_groups(papers, "test", "robot")
        self.assertEqual([paper["paper_id"] for paper in selected], ["a"])
        self.assertEqual(node["label"], "walking robot")
        self.assertEqual(scope, "topic")
        self.assertEqual(groups, {"a": ["walking"], "b": ["flying"]})

    def test_leaf_orders_by_relevance_and_branch_reports_coverage(self):
        papers = [
            {"paper_id": "a", "title": "Walking robot locomotion", "abstract": "Robot gait control",
             "has_abstract": True, "concept_ids": ["walking"]},
            {"paper_id": "b", "title": "Aerial navigation", "abstract": "Flying robot navigation",
             "has_abstract": True, "concept_ids": ["flying"]},
        ]
        leaf = recommend_coverage(papers, query="walking robot", strategy="relevance", limit=2)
        self.assertEqual(leaf["items"][0]["paper_id"], "a")
        branch = recommend_coverage(papers, query="robot", strategy="diverse", limit=2,
                                    groups_by_paper={"a": ["walking"], "b": ["flying"]})
        self.assertEqual(set(branch["covered_subtopic_ids"]), {"walking", "flying"})

    def test_coverage_api_has_fields_needed_by_page(self):
        papers = [{"paper_id": "a", "title": "Walking robot locomotion",
                   "abstract": "Robot gait control", "has_abstract": True,
                   "concept_ids": ["walking"], "retrieval_hits": []}]
        handler = Handler.__new__(Handler)
        handler.path = "/api/recommendations?" + urlencode({
            "domain": "reinforcement_learning", "mode": "coverage", "topic_id": "walking"})
        responses = []
        handler.send_json = lambda payload, status=200: responses.append((status, payload))
        with patch("backend.server.get_papers", return_value=papers), \
             patch("backend.server.topic_tree", return_value=TREE), \
             patch("backend.topic_scope.topic_tree", return_value=TREE):
            handler.do_GET()
        status, result = responses[0]
        self.assertEqual(status, 200)
        self.assertEqual(result["topic_id"], "walking")
        self.assertEqual(result["strategy"], "relevance")
        self.assertIn("new_subtopic_ids", result["items"][0]["selection"])


if __name__ == "__main__":
    unittest.main()
