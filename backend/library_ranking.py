"""Explainable topic relevance ordering for the saved paper library."""
from algorithms.embeddings import Encoder, cosine
from backend.domains import domain_graph, norm


def rank_library(papers, domain_id, topic_id, query):
    """Rank the current pool; never present merged collection order as Acemap rank."""
    if not papers:
        return {"query": query, "items": []}
    graph = domain_graph(domain_id)
    matched = graph["lookup"].get(norm(query))
    target_id = matched["id"] if matched else (topic_id if not query else None)
    descendants = set()
    if target_id:
        queue = list(graph["children"].get(target_id, ()))
        for child in queue:
            if child not in descendants:
                descendants.add(child)
                queue.extend(graph["children"].get(child, ()))
    titles = [paper.get("title") or "" for paper in papers]
    abstracts = [paper.get("abstract") or "" for paper in papers]
    encoder = Encoder([query] + titles + abstracts)
    query_vector = encoder.encode(query)
    items = []
    for paper, title, abstract in zip(papers, titles, abstracts):
        title_score = cosine(query_vector, encoder.encode(title))
        abstract_score = cosine(query_vector, encoder.encode(abstract)) if abstract else 0.0
        concepts = set(paper.get("concept_ids") or ())
        if target_id and target_id in concepts:
            bonus, concept_reason = 0.08, "命中当前 CSO 话题"
        elif target_id and concepts.intersection(descendants):
            bonus, concept_reason = 0.02, "命中下位 CSO 话题"
        else:
            bonus, concept_reason = 0.0, "未命中当前或下位 CSO 话题"
        score = 0.55 * title_score + 0.35 * abstract_score + bonus
        items.append({"paper_id": paper["paper_id"], "score": round(score, 6),
                      "title_similarity": round(title_score, 6),
                      "abstract_similarity": round(abstract_score, 6),
                      "concept_bonus": bonus, "concept_reason": concept_reason,
                      "strategy": "library_relevance"})
    items.sort(key=lambda item: (-item["score"], item["paper_id"]))
    for rank, item in enumerate(items, 1):
        item["selection_rank"] = rank
    return {"query": query, "items": items}
