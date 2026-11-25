"""Read the existing pilot without moving or modifying its source files."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PILOT_SRC = ROOT / "src"
if str(PILOT_SRC) not in sys.path:
    sys.path.insert(0, str(PILOT_SRC))

from graph import Graph  # noqa: E402
from search import compact  # noqa: E402


def load_papers():
    """Reuse pilot DOI/ID deduplication and read all saved real responses."""
    papers = {}
    for path in sorted((ROOT / "data" / "acemap_cache").glob("*.json")):
        response = json.loads(path.read_text(encoding="utf-8"))["response"]
        for raw in response["results"]:
            item = compact(raw)
            paper_id = item.pop("key")
            item["paper_id"] = paper_id
            item["source_id"] = item.pop("id")
            item["concept_ids"] = []  # A: fill from actual concept mapping.
            item["has_abstract"] = bool(item["abstract"].strip())
            if paper_id not in papers:
                item["cache_sources"] = []
                papers[paper_id] = item
            elif not papers[paper_id]["has_abstract"] and item["has_abstract"]:
                item["cache_sources"] = papers[paper_id]["cache_sources"]
                papers[paper_id] = item
            papers[paper_id]["cache_sources"].append(path.name)
    return list(papers.values())


def load_concepts():
    graph = Graph()
    return graph.data["nodes"]
