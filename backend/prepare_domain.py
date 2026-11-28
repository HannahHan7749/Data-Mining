"""Fetch and cache real Acemap papers for a CSO domain or arbitrary query."""
import argparse
from backend.domains import DOMAINS, domain_graph, expansion, label, norm
from backend.acemap_search import Client, compact
from backend.repository import get_papers, save_papers


def _fetch_plan(domain_id, query, requests, *, online=False, proxy=None):
    """Keep every Acemap candidate and record which query brought it in."""
    client = Client(mode="online" if online else "cache", proxy=proxy)
    records = {p["paper_id"]: p for p in get_papers(domain_id)}
    count, errors, completed, updated = 0, [], [], set()
    for request in requests:
        term, page = request["term"], request["page"]
        try:
            results, source = client.fetch(term, page=page)
        except Exception as exc:
            errors.append({"term": term, "page": page, "error": str(exc)})
            continue
        completed.append({**request, "results": len(results)})
        for rank, raw in enumerate(results, 1):
            item = compact(raw)
            key = item.pop("key")
            item["paper_id"] = key
            item["source_id"] = item.pop("id")
            item["has_abstract"] = bool(item.get("abstract", "").strip())
            previous = records.get(key)
            sources = list(previous.get("cache_sources", [])) if previous else []
            if source not in sources:
                sources.append(source)
            hits = list(previous.get("retrieval_hits", [])) if previous else []
            hit = {"query": term, "page": page, "rank": rank}
            if hit not in hits:
                hits.append(hit)
            if previous is None or (not previous.get("abstract") and item.get("abstract")):
                records[key] = {**(previous or {}), **item, "cache_sources": sources,
                                "retrieval_hits": hits}
                count += 1
                updated.add(key)
            elif len(sources) != len(previous.get("cache_sources", [])) or len(hits) != len(previous.get("retrieval_hits", [])):
                records[key] = {**previous, "cache_sources": sources, "retrieval_hits": hits}
                updated.add(key)
    if not completed and not records:
        raise RuntimeError("Acemap 未返回可保存论文：" + "; ".join(x["error"] for x in errors[:2]))
    if updated:
        save_papers(domain_id, [records[key] for key in updated])
    return {"domain_id": domain_id, "query": query, "new_papers": count,
            "total": len(records), "planned_requests": requests, "completed_requests": completed,
            "errors": errors, "message": "领域快照已保存；已有论文按稳定 ID 去重"}


def domain_collection_plan(domain_id):
    """A bounded first pass across a CSO field, its aliases and child topics."""
    graph = domain_graph(domain_id)
    root = graph["root"]
    term = DOMAINS[domain_id]["root"]
    requests = [{"term": term, "page": page, "relation": "领域主词"} for page in range(1, 4)]
    seen = {norm(term)}
    root_node = next(node for node in graph["nodes"] if node["id"] == root)
    for alias in root_node["aliases"]:
        if norm(alias) not in seen and len(requests) < 5:
            requests.append({"term": alias, "page": 1, "relation": "CSO 等价名称"})
            seen.add(norm(alias))
    children = sorted(graph["children"].get(root, ()),
                      key=lambda uri: (-len(graph["children"].get(uri, ())), label(uri)))
    for uri in children:
        child = label(uri)
        if norm(child) not in seen:
            requests.append({"term": child, "page": 1, "relation": "CSO 下位话题"})
            seen.add(norm(child))
        if sum(r["relation"] == "CSO 下位话题" for r in requests) >= 8:
            break
    return requests


def fetch_domain_initial(domain_id, *, online=False, proxy=None):
    """Broaden a new or existing field's pool without invoking a model API."""
    result = _fetch_plan(domain_id, DOMAINS[domain_id]["root"],
                         domain_collection_plan(domain_id), online=online, proxy=proxy)
    result["scope"] = "domain"
    return result


def fetch_query(domain_id, query, *, pages=2, online=False, proxy=None):
    if not query.strip():
        raise ValueError("请输入搜索词")
    if len(query) > 150:
        raise ValueError("搜索词过长")
    plan = expansion(domain_id, query)
    terms = [query] + plan["terms"][:2]
    requests = [{"term": term, "page": page, "relation": "原词" if term == query else "CSO 扩展"}
                for term in terms for page in range(1, pages + 1 if term == query else 2)]
    result = _fetch_plan(domain_id, query, requests, online=online, proxy=proxy)
    result["expansion"] = plan
    return result


def main():
    parser = argparse.ArgumentParser(description="Prepare a domain snapshot from real Acemap results")
    parser.add_argument("--domain", choices=DOMAINS, required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--pages", type=int, default=2)
    parser.add_argument("--online", action="store_true")
    parser.add_argument("--proxy")
    args = parser.parse_args()
    if not 1 <= args.pages <= 5:
        parser.error("pages must be 1..5")
    print(fetch_query(args.domain, args.query, pages=args.pages, online=args.online, proxy=args.proxy))


if __name__ == "__main__":
    main()
