"""Dynamic CSO domains persist without touching the project's real data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from algorithms.map_layout import build_map
from backend import domains, repository


class DynamicDomainTests(unittest.TestCase):
    def test_candidate_registration_restart_and_empty_pool(self):
        candidates = domains.domain_candidates("information retrieval")
        exact = next(candidate for candidate in candidates
                     if domains.norm(candidate["label"]) == "information retrieval")
        self.assertIn(exact["id"], domains.computer_topics())

        with tempfile.TemporaryDirectory() as directory:
            registry = Path(directory) / "domains.json"
            with patch.object(domains, "REGISTRY", registry), patch.object(repository, "DATA", Path(directory)):
                created = domains.register_domain(exact["id"])
                domain_id = created["id"]
                try:
                    self.assertTrue(created["created"])
                    self.assertEqual(domains.register_domain(exact["id"])["id"], domain_id)
                    self.assertFalse(domains.register_domain(exact["id"])["created"])
                    self.assertEqual(json.loads(registry.read_text())[domain_id]["root_uri"], exact["id"])
                    self.assertEqual(repository.get_papers(domain_id), [])
                    self.assertEqual(build_map(repository.get_papers(domain_id))["points"], [])
                    self.assertGreater(len(domains.topic_tree(domain_id)["nodes"]), 1)

                    # Rebuild the in-memory list as a fresh process would.
                    domains.DOMAINS.pop(domain_id)
                    domains._load_domains()
                    self.assertIn(domain_id, domains.DOMAINS)
                    self.assertEqual(domains.DOMAINS[domain_id]["root_uri"], exact["id"])
                finally:
                    domains.DOMAINS.pop(domain_id, None)
                    domains.domain_graph.cache_clear()
                    repository.get_papers.cache_clear()

    def test_rejects_non_cso_concept(self):
        with self.assertRaisesRegex(ValueError, "CSO"):
            domains.register_domain("https://example.invalid/topics/not-a-cso-concept")


if __name__ == "__main__":
    unittest.main()
