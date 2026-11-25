"""Checks for reproducible domain coverage and safe model output handling."""
import io
import json
import os
import unittest
from unittest.mock import patch

from backend.domains import domain_graph, expansion, map_paper
from backend.extract_facets import model_extract
from backend.author_hops import recommend_author_hops
from backend.search_enhancements import understand_query, precision_rerank


class FinalProjectTests(unittest.TestCase):
    def test_intent_and_graph_precision_are_explainable(self):
        intent = understand_query("recent research results on q-learning", 2026)
        self.assertEqual(intent["search_query"], "q-learning")
        self.assertEqual(intent["minimum_year"], 2021)
        papers = [
            {"key": "unrelated", "title": "Medical case report", "abstract": "", "score": .016},
            {"key": "related", "title": "Q-learning for control", "abstract": "", "score": .015},
        ]
        ranked = precision_rerank(papers, "q-learning")
        self.assertEqual(ranked["papers"][0]["key"], "related")
        self.assertIn("命中查询概念", ranked["papers"][0]["precision_reason"])

    def test_author_hops_distinguishes_direct_and_two_hop(self):
        papers = [
            {"paper_id": "seed", "authors": ["Alice"]},
            {"paper_id": "direct", "authors": ["Alice", "Bob"]},
            {"paper_id": "two", "authors": ["Bob", "Carol"]},
            {"paper_id": "other", "authors": ["Dave"]},
        ]
        result = recommend_author_hops(papers, "seed")
        self.assertEqual([(x["paper_id"], x["hop"]) for x in result["items"]],
                         [("direct", 1), ("two", 2)])

    def test_both_domain_graphs_have_searchable_topics(self):
        for domain, query in (("reinforcement_learning", "q-learning"),
                              ("data_mining", "data mining")):
            with self.subTest(domain=domain):
                graph = domain_graph(domain)
                self.assertGreater(len(graph["nodes"]), 20)
                self.assertIsNotNone(expansion(domain, query)["concept"])
                paper = {"title": query.title(), "abstract": ""}
                self.assertTrue(map_paper(paper, domain))

    def test_api_uses_deepseek_shape_and_rejects_unquoted_evidence(self):
        paper = {"paper_id": "sample", "title": "Robot navigation with Q-learning",
                 "abstract": "We propose Q-learning for robot navigation."}
        answer = {"problem": "robot navigation", "problem_evidence": "robot navigation",
                  "method": "Q-learning", "method_evidence": "Q-learning",
                  "application": "health", "application_evidence": "hospital"}
        response = {"choices": [{"message": {"content": json.dumps(answer)}}]}
        captured = {}

        def fake_open(request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data)
            return io.BytesIO(json.dumps(response).encode())

        with patch.dict(os.environ, {"MODEL_API_KEY": "test-key"}, clear=True):
            with patch("urllib.request.urlopen", side_effect=fake_open):
                result = model_extract(paper, "api", "deepseek-flash")
        self.assertEqual(captured["url"], "https://api.deepseek.com/chat/completions")
        self.assertEqual(captured["payload"]["response_format"], {"type": "json_object"})
        self.assertEqual(captured["payload"]["thinking"], {"type": "disabled"})
        self.assertEqual(captured["payload"]["max_tokens"], 1024)
        self.assertEqual(result["source"], "api:deepseek-flash")
        self.assertEqual(result["applications"], [])
        self.assertEqual(result["methods"][0]["evidence"], "Q-learning")


if __name__ == "__main__":
    unittest.main()
