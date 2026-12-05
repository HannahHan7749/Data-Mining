"""Experiment provenance works with source archives and Git checkouts."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from experiments.provenance import source_record


class ExperimentProvenanceTests(unittest.TestCase):
    def test_archive_does_not_inherit_parent_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            (parent / ".git").mkdir()
            root = parent / "download"
            root.mkdir()
            (root / "code.py").write_bytes(b"pass\n")
            with patch("experiments.provenance.subprocess.check_output") as git:
                record = source_record(root, ["code.py"])
            git.assert_not_called()
            self.assertEqual(record["source_type"], "source_archive")
            self.assertIsNone(record["git_head"])
            self.assertEqual(len(record["source_hashes"]["code.py"]), 64)

    def test_git_missing_or_failed_keeps_source_hashes(self):
        for error in (FileNotFoundError(), subprocess.CalledProcessError(128, "git")):
            with self.subTest(error=type(error).__name__), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                (root / ".git").mkdir()
                (root / "code.py").write_bytes(b"pass\n")
                with patch("experiments.provenance.subprocess.check_output", side_effect=error):
                    record = source_record(root, ["code.py"])
                self.assertIsNone(record["git_head"])
                self.assertIn("code.py", record["source_hashes"])

    def test_worktree_retains_commit_and_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
            with patch("experiments.provenance.subprocess.check_output", side_effect=["abc123\n", "changed.py\n"]):
                record = source_record(root, [])
            self.assertEqual(record["git_head"], "abc123")
            self.assertEqual(record["git_changes"], ["changed.py"])
            self.assertEqual(record["source_type"], "git_checkout")
