"""B owns topic-relevant coverage lists. Facet retrieval belongs to A."""


def recommend_coverage(papers, *, query="", limit=10):
    """Select a relevant, diverse list covering useful concept branches.

    Output items: [{paper_id, score, reason}], preserving ranking order.
    Facet and whole-paper seed search live in backend/facet_search.py.
    """
    return {
        "status": "not_implemented",
        "mode": "coverage",
        "seed_id": "",
        "items": [],
        "message": "覆盖式阅读清单由成员 B 实现；当前没有真实清单结果。",
    }
