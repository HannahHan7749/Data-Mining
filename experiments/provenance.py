"""Record source hashes and optional Git metadata for experiment runs."""
import hashlib
from pathlib import Path
import subprocess


def source_record(root, files):
    root = Path(root).resolve()
    record = {
        "source_type": "source_archive",
        "git_head": None,
        "git_changes": None,
        "source_hashes": {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in files
        },
    }
    # Check this directory's marker, so an archive nested in another repository
    # does not accidentally inherit its parent's commit. Worktrees use a file.
    if not (root / ".git").exists():
        return record
    try:
        commit = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return record
    record.update(source_type="git_checkout", git_head=commit)
    try:
        record["git_changes"] = subprocess.check_output(
            ["git", "-C", str(root), "diff", "--name-only", "HEAD"],
            text=True, stderr=subprocess.DEVNULL,
        ).splitlines()
    except (OSError, subprocess.CalledProcessError):
        pass
    return record
