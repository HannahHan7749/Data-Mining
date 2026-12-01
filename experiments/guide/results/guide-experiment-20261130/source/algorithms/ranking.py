"""Relevant, diverse, concept-covering reading list."""
from algorithms.embeddings import Encoder, cosine


def recommend_coverage(papers, *, query="", limit=10, diversity_weight=0.25, coverage_weight=0.1,
                       strategy="diverse", include_zero_relevance=False, groups_by_paper=None,
                       branch_weight=0.15):
    if strategy not in {"diverse", "relevance"}:
        raise ValueError("未知阅读清单排序方式")
    if strategy == "relevance":
        diversity_weight = coverage_weight = branch_weight = 0
    groups_by_paper = groups_by_paper or {}
    pool = [p for p in papers if p.get("has_abstract")]
    if not pool:
        return {"status": "ready", "mode": "coverage", "items": [], "strategy": strategy,
                "message": "当前话题没有可用摘要"}
    texts = [p["title"] + " " + p["abstract"] for p in pool]
    encoder = Encoder(texts)
    vectors = encoder.encode_texts(texts)
    qv = encoder.encode(query)
    relevance = [cosine(qv, v) if query else 1 for v in vectors]
    if query and strategy == "diverse":
        # A topic bonus must not pull a nearly unrelated paper into the guide.
        floor = 0.35 * max(relevance)
        eligible = [i for i, score in enumerate(relevance) if score > 0 and score >= floor]
    elif query:
        eligible = [i for i, score in enumerate(relevance)
                    if score > 0 or include_zero_relevance]
    else:
        eligible = list(range(len(pool)))
    if not eligible:
        return {"status": "ready", "mode": "coverage", "items": [], "strategy": strategy,
                "message": "当前论文池没有匹配主题"}
    selected, covered, covered_groups, contribution = [], set(), set(), {}
    while eligible and len(selected) < limit:
        def components(i):
            redundancy = max((cosine(vectors[i], vectors[j]) for j in selected), default=0)
            novel = sorted(set(pool[i].get("concept_ids") or []) - covered)
            new_groups = sorted(set(groups_by_paper.get(pool[i]["paper_id"], ())) - covered_groups)
            score = (0.65 * relevance[i] - diversity_weight * redundancy +
                     coverage_weight * min(len(novel), 2) + branch_weight * min(len(new_groups), 1))
            return score, redundancy, novel, new_groups
        best = max(eligible, key=lambda i: (components(i)[0], pool[i]["paper_id"]))
        eligible.remove(best)
        selection_score, redundancy, novelty, new_groups = components(best)
        selected.append(best)
        contribution[best] = {"selection_score": round(selection_score, 6),
                              "relevance": round(relevance[best], 6),
                              "redundancy": round(redundancy, 6),
                              "new_concept_ids": novelty,
                              "new_concept_count": len(novelty),
                              "new_subtopic_ids": new_groups,
                              "new_subtopic_count": len(new_groups)}
        covered.update(novelty)
        covered_groups.update(groups_by_paper.get(pool[best]["paper_id"], ()))
    items = [{"paper_id": pool[i]["paper_id"], "score": round(relevance[i], 4),
              "reason": ("按当前话题文本相关性排序" if strategy == "relevance" else
                         "主题相关；新增 %d 个已映射概念" % contribution[i]["new_concept_count"]),
              "selection_rank": rank, "selection": contribution[i], "strategy": strategy}
             for rank, i in enumerate(selected, 1)]
    return {"status": "ready", "mode": "coverage", "items": items,
            "strategy": strategy, "covered_subtopic_ids": sorted(covered_groups),
            "message": "阅读清单已生成 / Your reading path is ready."}
