"""The first collection should cover a field without requiring its name in titles."""
import unittest
from unittest.mock import Mock, patch

from backend.prepare_domain import domain_collection_plan, fetch_domain_initial


class DomainCollectionTests(unittest.TestCase):
    def test_plan_uses_root_pages_and_several_cso_children(self):
        plan = domain_collection_plan("data_mining")
        self.assertEqual([part["page"] for part in plan[:3]], [1, 2, 3])
        self.assertEqual({part["term"] for part in plan[:3]}, {"data mining"})
        self.assertGreaterEqual(len([part for part in plan if part["relation"] == "CSO 下位话题"]), 5)

    def test_keeps_paper_without_field_name_and_records_origin(self):
        paper = {"id": "https://example.org/paper/1", "title": "Clustering trajectories",
                 "abstract": "A study of moving objects.", "publication_year": 2024}
        client = Mock()
        client.fetch.return_value = ([paper], "data/acemap_cache/example.json")
        with patch("backend.prepare_domain.Client", return_value=client), \
             patch("backend.prepare_domain.get_papers", return_value=[]), \
             patch("backend.prepare_domain.save_papers") as save:
            result = fetch_domain_initial("data_mining", online=False)
        self.assertEqual(result["new_papers"], 1)
        self.assertEqual(result["total"], 1)
        saved = save.call_args.args[1]
        self.assertEqual(saved[0]["title"], "Clustering trajectories")
        self.assertEqual(len(saved[0]["retrieval_hits"]), len(result["planned_requests"]))
        self.assertEqual(client.fetch.call_count, len(result["planned_requests"]))


if __name__ == "__main__":
    unittest.main()
