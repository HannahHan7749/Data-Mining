"""One-paper extraction must be explicit, saved, and reusable."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import extract_facets


class OnDemandFacetTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path_patch = patch.object(extract_facets, "PATH", Path(self.folder.name) / "facets.json")
        self.path_patch.start()
        self.addCleanup(self.path_patch.stop)
        self.paper = {"paper_id": "paper-1", "title": "NLP study", "abstract": "We study NLP.",
                      "has_abstract": True}

    def test_extract_once_then_reuse_saved_result(self):
        record = {"paper_id": "paper-1", "status": "ready", "source": "api:deepseek-flash",
                  "problems": [], "methods": [], "applications": []}
        with patch.object(extract_facets, "get_papers", return_value=[self.paper]), \
                patch.object(extract_facets, "model_extract", return_value=record) as model:
            first, cached_first = extract_facets.extract_saved_paper("data_mining", "paper-1")
            second, cached_second = extract_facets.extract_saved_paper("data_mining", "paper-1")
        self.assertFalse(cached_first)
        self.assertTrue(cached_second)
        self.assertEqual(first, second)
        self.assertEqual(model.call_count, 1)
        self.assertEqual(json.loads(extract_facets.PATH.read_text())["paper-1"], record)

    def test_rejects_missing_paper_or_abstract_without_api_call(self):
        with patch.object(extract_facets, "get_papers", return_value=[self.paper]), \
                patch.object(extract_facets, "model_extract") as model:
            with self.assertRaisesRegex(ValueError, "不在当前领域"):
                extract_facets.extract_saved_paper("data_mining", "other")
            self.paper["has_abstract"] = False
            with self.assertRaisesRegex(ValueError, "没有摘要"):
                extract_facets.extract_saved_paper("data_mining", "paper-1")
            model.assert_not_called()

    def test_missing_key_does_not_write_result(self):
        with patch.object(extract_facets, "get_papers", return_value=[self.paper]), \
                patch.dict("os.environ", {}, clear=True):
            with self.assertRaisesRegex(ValueError, "MODEL_API_KEY"):
                extract_facets.extract_saved_paper("data_mining", "paper-1")
        self.assertFalse(extract_facets.PATH.exists())


if __name__ == "__main__":
    unittest.main()
