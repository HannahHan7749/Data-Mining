"""Regressions for stale collection snapshots and slow model requests."""
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from backend import extract_facets, repository


class ConcurrentUpdateTests(unittest.TestCase):
    def test_stale_save_preserves_abstract_and_unions_sources(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(repository, "DATA", Path(directory)):
            stale = {"paper_id": "p", "title": "Paper", "abstract": "", "has_abstract": False,
                     "cache_sources": ["second"], "retrieval_hits": [{"query": "second"}]}
            repository.save_papers("data_mining", [{**stale, "abstract": "Filled abstract",
                "has_abstract": True, "cache_sources": ["first"], "retrieval_hits": [{"query": "first"}]}])
            repository.save_papers("data_mining", [stale])
            saved = json.loads((Path(directory) / "data_mining.json").read_text())[0]
            self.assertEqual(saved["abstract"], "Filled abstract")
            self.assertTrue(saved["has_abstract"])
            self.assertEqual(saved["cache_sources"], ["first", "second"])
            self.assertEqual(saved["retrieval_hits"], [{"query": "first"}, {"query": "second"}])

    def test_slow_model_allows_other_writes_and_deduplicates_same_paper(self):
        entered, release = threading.Event(), threading.Event()
        paper = {"paper_id": "p", "title": "Paper", "abstract": "Abstract", "has_abstract": True}

        def model(paper, provider, name):
            if paper["paper_id"] == "p":
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("Test did not release model")
            return {"paper_id": paper["paper_id"], "status": "ready", "source": "api:deepseek-flash"}

        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory)
            with patch.object(extract_facets, "PATH", data / "facets.json"), \
                 patch.object(repository, "DATA", data), \
                 patch.object(extract_facets, "get_papers", return_value=[paper, {**paper, "paper_id": "q"}]), \
                 patch.object(extract_facets, "model_extract", side_effect=model) as mocked, \
                 ThreadPoolExecutor(max_workers=4) as workers:
                first = workers.submit(extract_facets.extract_saved_paper, "data_mining", "p")
                try:
                    self.assertTrue(entered.wait(2))
                    duplicate = workers.submit(extract_facets.extract_saved_paper, "data_mining", "p")
                    write = workers.submit(repository.save_papers, "data_mining", [paper])
                    write.result(timeout=2)
                    other = workers.submit(extract_facets.extract_saved_paper, "data_mining", "q")
                    self.assertFalse(other.result(timeout=2)[1])
                finally:
                    release.set()
                self.assertFalse(first.result(timeout=2)[1])
                self.assertTrue(duplicate.result(timeout=2)[1])
                self.assertEqual(mocked.call_count, 2)
                self.assertEqual(set(json.loads((data / "facets.json").read_text())), {"p", "q"})


if __name__ == "__main__":
    unittest.main()
