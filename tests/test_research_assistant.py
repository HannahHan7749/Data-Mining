import io
import json
import unittest
from unittest.mock import patch

from backend.query_intent import detect_intent
from backend.research_assistant import answer_question, generate_answer, retrieve_evidence


class IntentTests(unittest.TestCase):
    def test_routes_and_editable_targets(self):
        cases = [
            ("找论文 DOI:10.1000/example", "paper", "DOI:10.1000/example"),
            ("跨方向阅读清单 computer vision", "coverage", "computer vision"),
            ("同问题其他解法", "other_methods", ""),
            ("同方法的其他应用", "other_applications", ""),
            ("近五年关于机器人论文", "recent", "机器人"),
            ("这个方向有哪些方法？", "qa", "这个方向有哪些方法？"),
            ("q-learning有什么具体方法", "qa", "q-learning有什么具体方法"),
            ("q-learning有哪些应用", "qa", "q-learning有哪些应用"),
            ("reinforcement learning", "topic", "reinforcement learning"),
        ]
        for query, kind, target in cases:
            with self.subTest(query=query):
                result = detect_intent(query)
                self.assertEqual(result["intent"], kind)
                self.assertEqual(result["target"], target)


class AssistantTests(unittest.TestCase):
    def setUp(self):
        self.papers = [
            {"paper_id": "a", "title": "Walking Robot Control", "abstract": "A robot walks using reinforcement learning.", "year": 2023, "doi": ""},
            {"paper_id": "b", "title": "Robot Navigation", "abstract": "Navigation with a visual map.", "year": 2022, "doi": ""},
            {"paper_id": "c", "title": "No Abstract", "abstract": "", "year": 2021, "doi": ""},
        ]
        self.tree = {"root": "robot", "nodes": [
            {"id": "robot", "label": "robot", "children": ["walking"]},
            {"id": "walking", "label": "walking robot", "children": []},
        ]}

    def test_retrieval_respects_selected_topic(self):
        with patch("backend.topic_scope.topic_tree", return_value=self.tree), \
             patch("backend.research_assistant.get_papers", return_value=self.papers):
            self.papers[0]["concept_ids"] = ["walking"]
            self.papers[1]["concept_ids"] = []
            result = retrieve_evidence("test", "walking", "walking robot")
        self.assertEqual([source["paper_id"] for source in result], ["a"])

    def test_answer_requires_key_and_checkable_citation(self):
        sources = [{"paper_id": "a", "title": "Robot", "year": 2024,
                    "abstract": "A robot walks.", "doi": ""}]
        with patch.dict("os.environ", {"MODEL_API_KEY": ""}):
            with self.assertRaisesRegex(ValueError, "MODEL_API_KEY"):
                generate_answer("怎么走？", sources)
        response = {"choices": [{"message": {"content": "机器人可以行走。[1]"}}]}
        with patch.dict("os.environ", {"MODEL_API_KEY": "test-key"}), \
             patch("backend.research_assistant.urllib.request.urlopen",
                   return_value=io.BytesIO(json.dumps(response).encode())):
            answer, cited = generate_answer("怎么走？", sources)
        self.assertEqual(cited, [1])
        self.assertIn("[1]", answer)

    def test_no_evidence_does_not_call_model(self):
        with patch("backend.research_assistant.topic_tree", return_value=self.tree), \
             patch("backend.research_assistant.retrieve_evidence", return_value=[]), \
             patch("backend.research_assistant.generate_answer") as model:
            result = answer_question("test", "怎么走？", "walking")
        self.assertFalse(result["generated"])
        model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
