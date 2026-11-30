"""Whole-paper and evidence-aware facet retrieval over saved paper records."""
import re
import unicodedata
from algorithms.embeddings import Encoder, cosine

FIELDS = {"other_methods": ("problems", "methods"), "other_applications": ("methods", "applications")}
NAMES = {"problems": "研究问题", "methods": "方法", "applications": "应用场景"}
# The application mode retains its original cutoffs.
MIN_TARGET_SIMILARITY = .40
MAX_DIFFERENCE_SIMILARITY = .80
MODE_THRESHOLDS = {
    "other_methods": (.10, .35),
    "other_applications": (MIN_TARGET_SIMILARITY, MAX_DIFFERENCE_SIMILARITY),
}
ALIASES = {
    "pomdp": "partially observable markov decision process", "mdp": "markov decision process",
    "dqn": "deep q network", "ppo": "proximal policy optimization", "sac": "soft actor critic",
    "svm": "support vector machine", "cnn": "convolutional neural network", "gnn": "graph neural network",
    "rl": "reinforcement learning",
}
PLURALS = {"processes":"process", "networks":"network", "models":"model", "methods":"method",
           "algorithms":"algorithm", "applications":"application", "systems":"system", "machines":"machine"}
STOP = set("a an the of for in to and with on by using based approach method model framework algorithm".split())


def canonical_label(text):
    text = unicodedata.normalize("NFKC", text or "").lower()
    # An abbreviation in brackets repeats the expanded name rather than adding a second method.
    text = re.sub(r"\(([a-z0-9-]{2,10})\)", "", text)
    words = re.findall(r"[a-z0-9]+", text)
    expanded = []
    for word in words:
        if word.endswith("s") and word[:-1] in ALIASES: word = word[:-1]
        word = PLURALS.get(word, word)
        expanded.extend(ALIASES.get(word, word).split())
    return " ".join(word for word in expanded if word not in STOP)


def facet_text(record, field):
    return " ; ".join(x.get("label", "") for x in record.get(field, []) if x.get("label"))


def facet_comparisons(papers, facets, *, mode, seed_id):
    """Shared pair scores used by retrieval and the reproducible ablation runner."""
    target, difference = FIELDS[mode]
    seed = facets.get(seed_id, {})
    if not facet_text(seed, target) or not facet_text(seed, difference): return []
    pool = [p for p in papers if p["paper_id"] != seed_id and p.get("has_abstract")
            and facet_text(facets.get(p["paper_id"], {}), target)
            and facet_text(facets.get(p["paper_id"], {}), difference)]
    records = [seed] + [facets[p["paper_id"]] for p in pool]
    target_texts = [canonical_label(facet_text(f, target)) for f in records]
    diff_texts = [canonical_label(facet_text(f, difference)) for f in records]
    tv = Encoder(target_texts).encode_texts(target_texts)
    dv = Encoder(diff_texts).encode_texts(diff_texts)
    rows = []
    for index, paper in enumerate(pool, 1):
        candidate = records[index]
        target_score, diff_score = cosine(tv[0], tv[index]), cosine(dv[0], dv[index])
        identical = bool(diff_texts[0]) and set(diff_texts[0].split()) == set(diff_texts[index].split())
        rows.append({"paper_id": paper["paper_id"], "target_similarity": round(target_score, 6),
            "difference_similarity": round(diff_score, 6), "identical_difference": identical,
            "target_field": target, "difference_field": difference,
            "seed_source": seed.get("source", ""), "candidate_source": candidate.get("source", ""),
            "seed_target": seed[target], "candidate_target": candidate[target],
            "seed_difference": seed[difference], "candidate_difference": candidate[difference]})
    return rows


def recommend_facets(papers, facets, *, mode, seed_id, limit=5, use_difference=True, enforce_difference=True):
    if mode not in {"overall", *FIELDS}: raise ValueError("无效分面推荐模式")
    by_id = {p["paper_id"]: p for p in papers}
    if seed_id not in by_id: raise ValueError("请选择当前领域的有效种子论文")
    seed = by_id[seed_id]
    if not seed.get("has_abstract"):
        message = ("这篇论文没有摘要，无法比较标题与摘要的整体相似度。"
                   if mode == "overall" else
                   "这篇论文没有摘要，无法抽取研究问题、方法和应用场景，因此无法判断哪些论文符合当前比较方式。")
        return {"status":"needs_abstract", "mode":mode, "items":[], "message":message}
    if mode == "overall":
        pool = [p for p in papers if p["paper_id"] != seed_id and p.get("has_abstract")]
        texts = [seed["title"] + " " + seed["abstract"]] + [p["title"] + " " + p["abstract"] for p in pool]
        vectors = Encoder(texts).encode_texts(texts)
        items = [{"paper_id":p["paper_id"], "score":round(cosine(vectors[0], vector), 6), "reason":"标题与摘要整体相近 / Similar title and abstract"}
                 for p, vector in zip(pool, vectors[1:]) if cosine(vectors[0], vector) > 0]
    else:
        target, difference = FIELDS[mode]
        min_target, max_difference = MODE_THRESHOLDS[mode]
        target_weight, difference_weight = (.30, .70) if mode == "other_methods" else (.70, .30)
        if not facet_text(facets.get(seed_id, {}), target) or not facet_text(facets.get(seed_id, {}), difference):
            return {"status":"needs_facets", "mode":mode, "items":[], "message":"当前论文还缺少所需分面，请先完成抽取。"}
        items = []
        for comparison in facet_comparisons(papers, facets, mode=mode, seed_id=seed_id):
            same, other = comparison["target_similarity"], comparison["difference_similarity"]
            if same < min_target: continue
            if enforce_difference and (comparison["identical_difference"] or other >= max_difference): continue
            score = target_weight * same + difference_weight * (1-other) if use_difference else same
            original = facet_text(facets[seed_id], difference)
            alternative = facet_text(facets[comparison["paper_id"]], difference)
            reason = f"抽取的{NAMES[target]}文本相近；{NAMES[difference]}标签不同：{original} → {alternative}"
            items.append({"paper_id":comparison["paper_id"], "score":round(score, 6), "reason":reason,
                          "comparison":{**comparison, "min_target_similarity":min_target,
                                        "max_difference_similarity":max_difference}})
    items.sort(key=lambda x:(-x["score"], x["paper_id"]))
    items = items[:limit]
    return {"status":"ready", "mode":mode, "seed_id":seed_id, "items":items,
            "message":f"找到 {len(items)} 篇关联论文 / {len(items)} related papers found."}
