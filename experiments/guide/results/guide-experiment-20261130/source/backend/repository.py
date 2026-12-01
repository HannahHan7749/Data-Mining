"""Shared paper storage with per-domain snapshots."""
import json
from functools import lru_cache
from pathlib import Path
from backend.domains import ROOT, DOMAINS, concepts, map_paper
from backend.file_lock import exclusive_lock

DATA = ROOT / "data/open_project"


def _cached_retrieval_hits(paper):
    """Recover query/page/rank from legacy cache references without editing snapshots."""
    hits = []
    source_id = paper.get("source_id")
    if not source_id:
        return hits
    for source in paper.get("cache_sources", []):
        cache = DATA.parent / "acemap_cache" / Path(source).name
        if not cache.is_file():
            continue
        try:
            saved = json.loads(cache.read_text(encoding="utf-8"))
            params = saved["params"]
            results = saved["response"]["results"]
            rank = next((i for i, item in enumerate(results, 1)
                         if item.get("id") == source_id), None)
            if rank is not None and params.get("keyword"):
                hit = {"query": params["keyword"], "page": params.get("page", 1), "rank": rank}
                if hit not in hits:
                    hits.append(hit)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return hits


def domain_path(domain_id):
    if domain_id not in DOMAINS:
        raise ValueError("未知研究领域")
    return DATA / (domain_id + ".json")


@lru_cache(maxsize=8)
def _get_papers(domain_id, version):
    path = domain_path(domain_id)
    papers = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    for paper in papers:
        if not paper.get("retrieval_hits"):
            paper["retrieval_hits"] = _cached_retrieval_hits(paper)
        paper["concept_ids"] = map_paper(paper, domain_id)
        paper["has_abstract"] = bool((paper.get("abstract") or "").strip())
    return papers


def get_papers(domain_id="reinforcement_learning"):
    path = domain_path(domain_id)
    stat = path.stat() if path.exists() else None
    return _get_papers(domain_id, (stat.st_mtime_ns, stat.st_size) if stat else None)


get_papers.cache_clear = _get_papers.cache_clear


def save_papers(domain_id, papers):
    path = domain_path(domain_id)
    lock_path = path.with_suffix(".lock")
    with exclusive_lock(lock_path):
        current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        by_id = {p["paper_id"]: p for p in current}
        for paper in papers:
            previous = by_id.get(paper["paper_id"], {})
            merged = {**previous, **paper}
            # A collector may have started before another writer filled this abstract.
            if previous.get("abstract") and not (paper.get("abstract") or "").strip():
                merged["abstract"] = previous["abstract"]
            if "abstract" in merged:
                merged["has_abstract"] = bool((merged["abstract"] or "").strip())
            for field in ("cache_sources", "retrieval_hits"):
                if field in previous or field in paper:
                    combined = list(previous.get(field) or [])
                    for value in paper.get(field) or []:
                        if value not in combined:
                            combined.append(value)
                    merged[field] = combined
            by_id[paper["paper_id"]] = merged
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(list(by_id.values()), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
    get_papers.cache_clear()


def get_facets(paper_id):
    path = DATA / "facets.json"
    records = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"paper_id": paper_id, "status": "not_processed", "problems": [], "methods": [], "applications": []} | records.get(paper_id, {})


def get_concepts(domain_id="reinforcement_learning"):
    return concepts(domain_id)
