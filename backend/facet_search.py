"""A owns the complete seed-paper retrieval feature, including its baseline."""


def recommend_facets(papers, facets, *, mode, seed_id, limit=5):
    """Modes: overall, other_methods, other_applications.

    A implements both whole-paper similarity and problem/method retrieval.
    B's algorithms.embeddings.encode_texts can be reused for shared encoding.
    Return items [{paper_id, score, reason}] in recommendation order.
    """
    return {
        "status": "not_implemented",
        "mode": mode,
        "seed_id": seed_id,
        "items": [],
        "message": "种子论文与问题—方法检索由成员 A 实现；当前没有真实推荐结果。",
    }
