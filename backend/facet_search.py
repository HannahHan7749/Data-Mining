"""Whole-paper and evidence-aware facet search over prepared records."""
from algorithms.embeddings import Encoder, cosine


def recommend_facets(papers, facets, *, mode, seed_id, limit=5):
    by_id = {p["paper_id"]: p for p in papers}
    seed = by_id[seed_id]
    pool = [p for p in papers if p["paper_id"] != seed_id and p.get("has_abstract")]
    if not seed.get("has_abstract"):
        return {"status": "ready", "mode": mode, "items": [], "message": "种子没有摘要"}
    texts = [seed["title"] + " " + seed["abstract"]] + [p["title"] + " " + p["abstract"] for p in pool]
    encoder = Encoder(texts)
    if mode == "overall":
        target, vectors = encoder.encode(texts[0]), encoder.encode_texts(texts[1:])
        ranked = [(cosine(target, v), p, "标题摘要整体相似") for p, v in zip(pool, vectors)]
    else:
        target_field, difference_field = (("problems", "methods") if mode == "other_methods"
                                           else ("methods", "applications"))
        seed_f = facets.get(seed_id, {})
        if not seed_f.get(target_field) or not seed_f.get(difference_field):
            return {"status": "needs_facets", "mode": mode, "items": [],
                    "message": "该论文没有完整分面；先运行离线抽取"}
        candidates = [(p, facets.get(p["paper_id"], {})) for p in pool]
        candidates = [(p, f) for p, f in candidates if f.get(target_field) and f.get(difference_field)]
        target_texts = [seed_f[target_field][0]["label"]] + [f[target_field][0]["label"] for _, f in candidates]
        diff_texts = [seed_f[difference_field][0]["label"]] + [f[difference_field][0]["label"] for _, f in candidates]
        facet_encoder = Encoder(target_texts + diff_texts)
        target_vec = facet_encoder.encode(target_texts[0]); diff_vec = facet_encoder.encode(diff_texts[0])
        ranked = []
        for p, f in candidates:
            same = cosine(target_vec, facet_encoder.encode(f[target_field][0]["label"]))
            other = cosine(diff_vec, facet_encoder.encode(f[difference_field][0]["label"]))
            if same >= 0.12:
                ranked.append((0.7 * same + 0.3 * (1 - other), p,
                               "目标分面相似 %.2f；另一分面差异信号 %.2f" % (same, 1-other)))
    ranked.sort(key=lambda x: (-x[0], x[1]["paper_id"]))
    items = [{"paper_id": p["paper_id"], "score": round(score, 4), "reason": reason}
             for score, p, reason in ranked[:limit]]
    return {"status": "ready", "mode": mode, "seed_id": seed_id, "items": items,
            "message": "按已保存分面计算；规则分面仅供试用，差异分数需人工核对"}
