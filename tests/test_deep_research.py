import json
import unittest
from unittest.mock import patch

from backend.deep_research import make_plan, retrieve_plan, run_deep_research, write_report
from backend.query_intent import detect_intent


class DeepResearchTests(unittest.TestCase):
    def test_intent_and_plan_are_bounded(self):
        self.assertEqual(detect_intent("深入研究 q-learning")["intent"], "deep_research")
        plan = {"tasks": [
            {"question": "主要方法", "search_terms": ["q-learning methods"]},
            {"question": "应用", "search_terms": ["q-learning applications"]},
        ]}
        with patch("backend.deep_research.call_model", return_value=json.dumps(plan)):
            tasks = make_plan("q-learning", "reinforcement learning")
        self.assertEqual(len(tasks), 2)
        with patch("backend.deep_research.call_model", return_value=json.dumps({"tasks": plan["tasks"] * 3})):
            with self.assertRaisesRegex(ValueError, "2–4"):
                make_plan("q-learning", "reinforcement learning")

    def test_each_task_retrieves_and_deduplicates_sources(self):
        papers = [
            {"paper_id": "a", "title": "Q-learning for robot control", "abstract": "Q-learning controls robots.", "year": 2020},
            {"paper_id": "b", "title": "Q-learning applications", "abstract": "Applications of Q-learning in navigation.", "year": 2021},
            {"paper_id": "c", "title": "Unrelated", "abstract": "Biology study.", "year": 2022},
        ]
        tasks = [{"question": "方法", "search_terms": ["q-learning control"]},
                 {"question": "应用", "search_terms": ["q-learning applications"]}]
        ranked, sources = retrieve_plan(papers, tasks)
        self.assertEqual(len({item["paper_id"] for item in sources}), len(sources))
        self.assertTrue(all(hit["source_number"] <= len(sources) for task in ranked for hit in task["candidates"]))
        self.assertNotIn("c", {item["paper_id"] for item in sources})

    def test_report_rejects_unknown_citation(self):
        tasks = [{"question": "方法", "search_terms": ["q-learning"], "candidates": [{"source_number": 1}]}]
        sources = [{"paper_id": "a", "title": "Q-learning", "year": 2020, "abstract": "A method."}]
        with patch("backend.deep_research.call_model", return_value="使用了某方法。[2]"):
            with self.assertRaisesRegex(ValueError, "编号"):
                write_report("有哪些方法", "reinforcement learning", tasks, sources)

    def test_workflow_stays_in_selected_scope(self):
        tree = {"root": "robot", "nodes": [
            {"id": "robot", "label": "robot", "children": ["walking"]},
            {"id": "walking", "label": "walking robot", "children": []},
        ]}
        papers = [
            {"paper_id": "a", "title": "Walking robot control", "abstract": "A walking robot control method.",
             "concept_ids": ["walking"], "year": 2023},
            {"paper_id": "b", "title": "Robot navigation", "abstract": "Navigation method.",
             "concept_ids": [], "year": 2022},
        ]
        plan = [{"question": "控制", "search_terms": ["walking robot control"]},
                {"question": "方法", "search_terms": ["robot method"]}]
        with patch("backend.deep_research.topic_tree", return_value=tree), \
             patch("backend.topic_scope.topic_tree", return_value=tree), \
             patch("backend.deep_research.get_papers", return_value=papers), \
             patch("backend.deep_research.make_plan", return_value=plan), \
             patch("backend.deep_research.write_report", return_value=("研究概览。[1]", [1])):
            result = run_deep_research("test", "机器人如何行走？", "walking")
        self.assertEqual([source["paper_id"] for source in result["sources"]], ["a"])
        self.assertEqual(result["topic_id"], "walking")


if __name__ == "__main__":
    unittest.main()
