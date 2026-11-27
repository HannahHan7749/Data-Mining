"""Post-process the Pilot search with explicit, inspectable CSO evidence."""
import re
from datetime import datetime

from backend.domains import domain_graph, map_paper, norm


def understand_query(text, current_year=None):
    """Recognize a small set of natural-language intents without calling an LLM."""
    text = text.strip()
    year = current_year or datetime.now().year
    minimum_year = None
    match = re.fullmatch(
        r"(?:recent|latest)\s+(?:research results|research|papers|studies)\s+(?:on|about|in)\s+(.+?)\.?",
        text, flags=re.IGNORECASE,
    )
    if match:
        text = match.group(1).strip()
        minimum_year = year - 5
    return {"search_query": text, "minimum_year": minimum_year,
            "interpretation": f"近五年（{minimum_year} 年起）" if minimum_year else "关键词查询"}


def precision_rerank(papers, query, domain_id="reinforcement_learning"):
    """Give bounded bonuses for an exact CSO concept or its direct children."""
    graph = domain_graph(domain_id)
    concept = graph["lookup"].get(norm(query))
    if not concept:
        return {"concept": None, "papers": [dict(p, precision_score=p.get("score", 0), precision_bonus=0,
                                           precision_reason="未匹配 CSO 概念，保留融合排序")
                                           for p in papers]}
    root = concept["id"]
    children = graph["children"].get(root, set())
    ranked = []
    for paper in papers:
        hits = set(map_paper(paper, domain_id))
        if root in hits:
            bonus, reason = 0.03, f"标题或摘要命中查询概念：{concept['label']}"
        elif hits & children:
            names = {node["id"]: node["label"] for node in graph["nodes"]}
            matched = sorted(names[x] for x in hits & children)
            bonus, reason = 0.01, f"命中直接下位概念：{', '.join(matched[:3])}"
        else:
            bonus, reason = 0.0, "未命中查询概念及其直接下位概念"
        ranked.append(dict(paper, precision_score=paper["score"] + bonus,
                           precision_bonus=bonus, precision_reason=reason))
    ranked.sort(key=lambda p: (-p["precision_score"], p["key"]))
    return {"concept": concept["label"], "papers": ranked}


def compare_pilot(query):
    from backend.acemap_search import Client, search

    intent = understand_query(query)
    result = search(intent["search_query"], Client(mode="cache"))
    minimum_year = intent["minimum_year"]
    if minimum_year:
        for key in ("baseline", "equal_budget", "enhanced"):
            result[key] = [p for p in result[key] if isinstance(p.get("year"), int)
                           and p["year"] >= minimum_year]
        fair_ids = {p["key"] for p in result["equal_budget"]}
        for paper in result["enhanced"]:
            paper["new_vs_equal_budget"] = paper["key"] not in fair_ids
        result["metrics"]["new_vs_equal_budget"] = sum(p["new_vs_equal_budget"]
                                                       for p in result["enhanced"])
    result["intent"] = intent
    result["precision"] = precision_rerank(result["enhanced"], result["search_query"])
    return result
