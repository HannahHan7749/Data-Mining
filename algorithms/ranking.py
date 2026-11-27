"""Relevant, diverse, concept-covering reading list."""
from algorithms.embeddings import Encoder, cosine


def recommend_coverage(papers, *, query="", limit=10, diversity_weight=0.25, coverage_weight=0.1):
    pool = [p for p in papers if p.get("has_abstract")]
    if not pool:
        return {"status": "ready", "mode": "coverage", "items": [], "message": "当前领域没有可用摘要"}
    texts = [p["title"] + " " + p["abstract"] for p in pool]
    encoder = Encoder(texts)
    vectors = encoder.encode_texts(texts)
    qv = encoder.encode(query)
    relevance = [cosine(qv, v) if query else 1 for v in vectors]
    eligible = [i for i, score in enumerate(relevance) if score > 0] if query else list(range(len(pool)))
    if not eligible:
        return {"status": "ready", "mode": "coverage", "items": [], "message": "当前论文池没有匹配主题"}
    selected, covered, contribution = [], set(), {}
    while eligible and len(selected) < limit:
        def score(i):
            redundancy = max((cosine(vectors[i], vectors[j]) for j in selected), default=0)
            novel = len(set(pool[i].get("concept_ids") or []) - covered)
            return 0.65 * relevance[i] - diversity_weight * redundancy + coverage_weight * min(novel, 2)
        best = max(eligible, key=lambda i: (score(i), pool[i]["paper_id"]))
        eligible.remove(best)
        novelty = set(pool[best].get("concept_ids") or []) - covered
        selected.append(best)
        contribution[best] = len(novelty)
        covered.update(novelty)
    items = [{"paper_id": pool[i]["paper_id"], "score": round(relevance[i], 4),
              "reason": "主题相关；新增 %d 个已映射概念" % contribution[i]}
             for i in selected]
    return {"status": "ready", "mode": "coverage", "items": items,
            "message": "阅读清单已生成 / Your reading path is ready."}
