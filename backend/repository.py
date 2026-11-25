"""A owns the shared paper/facet data read by both algorithms and frontend."""

import json

from backend.pilot_adapter import ROOT, load_concepts, load_papers

FACETS_PATH = ROOT / "data" / "open_project" / "facets.json"


def get_papers():
    return load_papers()


def get_concepts():
    return load_concepts()


def get_facets(paper_id):
    """Read A's cached output. No model is invoked by a browser click."""
    records = json.loads(FACETS_PATH.read_text(encoding="utf-8")) if FACETS_PATH.exists() else {}
    if paper_id in records:
        return {**records[paper_id], "paper_id": paper_id}
    return {
        "paper_id": paper_id,
        "status": "not_processed",
        "problems": [],
        "methods": [],
    }
