"""Explain one- and two-hop author links among saved papers."""
import re


def author_key(name):
    return re.sub(r"\s+", " ", name.strip().casefold())


def recommend_author_hops(papers, seed_id, limit=10):
    by_id = {p["paper_id"]: p for p in papers}
    seed = by_id.get(seed_id)
    if seed is None:
        raise ValueError("请选择当前领域的有效种子论文")
    seed_authors = {author_key(a): a for a in seed.get("authors", []) if a.strip()}
    if not seed_authors:
        return {"items": [], "message": "当前论文没有作者信息，无法追踪作者关系"}
    direct = []
    coauthors = {}
    for paper in papers:
        if paper["paper_id"] == seed_id:
            continue
        names = {author_key(a): a for a in paper.get("authors", []) if a.strip()}
        shared = set(names) & set(seed_authors)
        if shared:
            direct.append((paper, shared))
            for key in set(names) - set(seed_authors):
                coauthors.setdefault(key, set()).update(shared)
    items = []
    for paper, shared in direct:
        names = sorted(seed_authors[key] for key in shared)
        items.append(dict(paper_id=paper["paper_id"], reason=f"同作者：{', '.join(names[:3])}",
                          hop=1, score=len(shared)))
    for paper in papers:
        if paper["paper_id"] == seed_id or any(x[0]["paper_id"] == paper["paper_id"] for x in direct):
            continue
        names = {author_key(a): a for a in paper.get("authors", []) if a.strip()}
        bridges = sorted(set(names) & set(coauthors))
        if bridges:
            bridge = bridges[0]
            source = sorted(seed_authors[key] for key in coauthors[bridge])[0]
            items.append(dict(paper_id=paper["paper_id"],
                              reason=f"两跳作者关系：{source} → {names[bridge]} → 此论文",
                              hop=2, score=len(bridges)))
    items.sort(key=lambda x: (x["hop"], -x["score"], x["paper_id"]))
    return {"items": items[:limit], "message": f"找到 {len(items)} 篇有可追溯作者关系的工作（限已保存论文）"}
