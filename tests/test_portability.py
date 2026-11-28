"""Regression checks for cross-platform storage and browser assets."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from backend import repository
from backend.file_lock import exclusive_lock
from backend.server import Handler


class PortabilityTests(unittest.TestCase):
    def test_legacy_acemap_cache_recovers_original_query_rank(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "open_project"
            cache = root / "acemap_cache"
            data.mkdir(); cache.mkdir()
            (cache / "response.json").write_text(json.dumps({
                "params": {"keyword": "partially observable markov decision process", "page": 1},
                "response": {"results": [{"id": "other"}, {"id": "target"}]}}), encoding="utf-8")
            paper = {"source_id": "target", "cache_sources": ["response.json"]}
            with patch.object(repository, "DATA", data):
                self.assertEqual(repository._cached_retrieval_hits(paper), [{
                    "query": "partially observable markov decision process", "page": 1, "rank": 2}])

    def test_concurrent_saves_preserve_unicode_and_merge_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "中文论文"
            data.mkdir()
            with patch.object(repository, "DATA", data):
                def save(index):
                    repository.save_papers("data_mining", [
                        {"paper_id": str(index), "title": "数据挖掘与研究地图"}])

                with ThreadPoolExecutor(max_workers=4) as workers:
                    list(workers.map(save, range(12)))
                repository.save_papers("data_mining", [{"paper_id": "0", "title": "更新论文"}])
                records = json.loads((data / "data_mining.json").read_text(encoding="utf-8"))
                self.assertEqual(len(records), 12)
                self.assertEqual(next(p for p in records if p["paper_id"] == "0")["title"], "更新论文")
                self.assertTrue(all(p["title"] == "数据挖掘与研究地图"
                                    for p in records if p["paper_id"] != "0"))
        repository.get_papers.cache_clear()

    def test_file_lock_releases_after_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "papers.lock"
            with self.assertRaises(ValueError):
                with exclusive_lock(path):
                    raise ValueError("test")
            with exclusive_lock(path):
                self.assertTrue(path.exists())

    def test_javascript_type_ignores_os_file_associations(self):
        handler = object.__new__(Handler)
        with patch.object(Handler, "send_bytes") as send:
            with patch("backend.server.mimetypes.guess_type", return_value=("text/plain", None)):
                handler.serve_frontend("/app.js")
        self.assertEqual(send.call_args.args[1], "application/javascript; charset=utf-8")
