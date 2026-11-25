"""Fetch and cache real Acemap papers for a CSO domain or arbitrary query."""
import argparse
from backend.domains import DOMAINS, expansion
from backend.acemap_search import Client, compact
from backend.repository import get_papers, save_papers


def fetch_query(domain_id, query, *, pages=2, online=False, proxy=None):
    if not query.strip():
        raise ValueError("请输入搜索词")
    if len(query) > 150:
        raise ValueError("搜索词过长")
    plan = expansion(domain_id, query)
    terms = [query] + plan["terms"][:2]
    client = Client(mode="online" if online else "cache", proxy=proxy)
    records = {p["paper_id"]: p for p in get_papers(domain_id)}
    count, errors = 0, []
    for term in terms:
        for page in range(1, pages + 1 if term == query else 2):
            try:
                results, source = client.fetch(term, page=page)
            except Exception as exc:
                errors.append({"term": term, "page": page, "error": str(exc)})
                continue
            for raw in results:
                item = compact(raw)
                key = item.pop("key")
                item["paper_id"] = key
                item["source_id"] = item.pop("id")
                item["cache_sources"] = [source]
                item["has_abstract"] = bool(item.get("abstract", "").strip())
                if key not in records or (not records[key].get("abstract") and item["abstract"]):
                    records[key] = item
                    count += 1
    if not count and not records:
        raise RuntimeError("Acemap 未返回可保存论文：" + "; ".join(x["error"] for x in errors[:2]))
    if count:
        save_papers(domain_id, list(records.values()))
    # RL pilot snapshot remains immutable; online new RL records are not merged into it.
    return {"domain_id": domain_id, "query": query, "expansion": plan,
            "new_papers": count, "total": len(records), "errors": errors,
            "message": "领域快照已保存；已有论文按稳定 ID 去重"}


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
