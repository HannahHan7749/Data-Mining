"""Stable 2D random projection of the same TF-IDF paper vectors."""
import hashlib
import math
from algorithms.embeddings import Encoder


def _sign(word, axis):
    byte = hashlib.sha256((axis + ':' + word).encode()).digest()[0]
    return 1 if byte & 1 else -1


def build_map(papers):
    if not papers:
        return {"status": "ready", "points": []}
    texts = [(p.get("title") or "") + " " + (p.get("abstract") or "") for p in papers]
    vectors = Encoder(texts).encode_texts(texts)
    coords = [(sum(v * _sign(w, 'x') for w, v in vector.items()),
               sum(v * _sign(w, 'y') for w, v in vector.items())) for vector in vectors]
    bounds = [(min(x[i] for x in coords), max(x[i] for x in coords)) for i in (0, 1)]
    def scale(value, axis):
        lo, hi = bounds[axis]
        return 0.5 if hi == lo else (value - lo) / (hi - lo)
    points = [{"paper_id": p["paper_id"], "x": round(scale(x, 0), 4),
               "y": round(scale(y, 1), 4), "concept_id": (p.get("concept_ids") or [None])[0]}
              for p, (x, y) in zip(papers, coords)]
    return {"status": "ready", "points": points, "method": "固定 TF-IDF 随机投影；二维位置仅供浏览"}
