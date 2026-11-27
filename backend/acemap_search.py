"""Acemap search, recorded-response replay and weighted reciprocal rank fusion."""

import argparse
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from backend.graph_search import Graph, ROOT

ENDPOINT = "https://acemap.info/api/v1/work/search"


class Client:
    def __init__(self, mode="cache", proxy=None):
        self.mode = mode
        self.directory = ROOT / "data/acemap_cache"
        self.directory.mkdir(exist_ok=True)
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({"https": proxy, "http": proxy})
            if proxy
            else urllib.request.ProxyHandler()
        )

    def fetch(self, query, page=1, size=10):
        params = dict(keyword=query, order="desc", page=page, size=size)
        url = ENDPOINT + "?" + urllib.parse.urlencode(params)
        key = hashlib.sha256(url.encode()).hexdigest()
        path = self.directory / (key + ".json")
        if path.exists():
            envelope = json.loads(path.read_text(encoding="utf-8"))
            body = envelope["response"]
            if envelope["url"] != url or envelope["response_sha256"] != digest(body):
                raise ValueError("缓存校验失败: " + str(path))
        elif self.mode == "cache":
            raise RuntimeError(
                "没有该查询的离线响应，请使用在线模式: " + query + " page=" + str(page)
            )
        else:
            for attempt in range(3):
                try:
                    req = urllib.request.Request(
                        url,
                        headers={
                            "User-Agent": "AI3602-PilotProject/1.0",
                            "Accept": "application/json",
                        },
                    )
                    with self.opener.open(req, timeout=30) as r:
                        body = json.load(r)
                    if not isinstance(body, dict) or not isinstance(
                        body.get("results"), list
                    ):
                        raise ValueError("接口响应缺少 results 列表")
                    envelope = dict(
                        url=url,
                        params=params,
                        retrieved_at=datetime.now(timezone.utc).isoformat(),
                        response_sha256=digest(body),
                        response=body,
                    )
                    tmp = path.with_suffix(".tmp")
                    tmp.write_text(
                        json.dumps(envelope, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8",
                    )
                    tmp.replace(path)
                    time.sleep(0.25)
                    break
                except (urllib.error.URLError, TimeoutError) as e:
                    if attempt == 2:
                        raise RuntimeError("Acemap 请求失败: " + str(e)) from e
                    time.sleep(1 + attempt)
        if not isinstance(body.get("results"), list):
            raise ValueError("无效响应")
        return body["results"], str(path.relative_to(ROOT))


def digest(x):
    return hashlib.sha256(
        json.dumps(
            x, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def identity(p):
    doi = (p.get("doi") or "").strip().lower()
    for prefix in (
        "https://doi.org/",
        "http://doi.org/",
        "http://dx.doi.org/",
        "https://dx.doi.org/",
        "doi:",
    ):
        if doi.startswith(prefix):
            doi = doi[len(prefix) :]
    if doi:
        return "doi:" + doi
    if p.get("id"):
        return "id:" + str(p["id"])
    return (
        "title-year:"
        + str(p.get("publication_year"))
        + ":"
        + str(p.get("title") or p.get("display_name") or "").strip().lower()
    )


def compact(p):
    location = p.get("primary_location") or {}
    doi = p.get("doi") or ""
    return dict(
        key=identity(p),
        id=p.get("id"),
        title=p.get("title") or p.get("display_name") or "(无标题)",
        year=p.get("publication_year"),
        doi=doi,
        url=location.get("landing_page_url")
        or (
            doi if doi.startswith("http") else ("https://doi.org/" + doi if doi else "")
        ),
        authors=[
            (a.get("author") or {}).get("display_name", "")
            for a in p.get("authorships", [])
        ],
        abstract=p.get("abstract") or "",
    )


def fuse(lists, k=60):
    papers = {}
    for query, weight, items in lists:
        seen = set()
        for rank, p in enumerate(items, 1):
            key = identity(p)
            if key in seen:
                continue
            seen.add(key)
            if key not in papers:
                papers[key] = {**compact(p), "score": 0.0, "hits": []}
            papers[key]["score"] += weight / (k + rank)
            papers[key]["hits"].append(dict(query=query, rank=rank, weight=weight))
    return sorted(papers.values(), key=lambda p: (-p["score"], p["key"]))


def unique(items):
    result = []
    seen = set()
    for p in items:
        if identity(p) not in seen:
            seen.add(identity(p))
            result.append(compact(p))
    return result


def search(query, client=None):
    query = query.strip()
    if not query:
        raise ValueError("请输入关键词")
    if len(query) > 200:
        raise ValueError("关键词不能超过 200 个字符")
    g = Graph()
    plan = g.plan(query)
    input_query = query
    query = plan["search_query"]
    client = client or Client()
    size = g.config["page_size"]
    sources = []
    errors = []
    original, path = client.fetch(query, size=size)
    sources.append(path)
    lists = [(query, 1.0, original)]
    for e in plan["expansions"]:
        try:
            items, path = client.fetch(e["term"], size=size)
            sources.append(path)
            lists.append((e["term"], e["weight"], items))
        except Exception as exc:
            errors.append(dict(stage="expansion", query=e["term"], error=str(exc)))
    # Same planned request budget: original page 1 plus pages 2..N.
    budget = 1 + len(plan["expansions"])
    equal = list(original)
    for page in range(2, budget + 1):
        try:
            items, path = client.fetch(query, page=page, size=size)
            sources.append(path)
            equal.extend(items)
        except Exception as exc:
            errors.append(dict(stage="equal_budget", page=page, error=str(exc)))
    baseline = unique(original)
    fair = unique(equal)
    enhanced = fuse(lists, g.config["rrf_k"])
    bkeys = {p["key"] for p in baseline}
    fkeys = {p["key"] for p in fair}
    # No expansion: preserve API order exactly, including score ties caused by duplicates.
    if len(lists) == 1:
        lookup = {p["key"]: p for p in enhanced}
        enhanced = [lookup[p["key"]] for p in baseline]
    for p in enhanced:
        p.update(
            new_vs_first_page=p["key"] not in bkeys,
            new_vs_equal_budget=p["key"] not in fkeys,
        )
    return dict(
        query=input_query,
        search_query=query,
        status="partial" if errors else "ok",
        plan=plan,
        baseline=baseline,
        enhanced=enhanced,
        equal_budget=fair,
        metrics=dict(
            first_page_unique=len(baseline),
            enhanced_unique=len(enhanced),
            equal_budget_unique=len(fair),
            new_vs_first_page=sum(p["new_vs_first_page"] for p in enhanced),
            new_vs_equal_budget=sum(p["new_vs_equal_budget"] for p in enhanced),
            planned_requests_per_method=budget,
            successful_enhanced_requests=len(lists),
            equal_budget_complete=not any(e["stage"] == "equal_budget" for e in errors),
        ),
        errors=errors,
        sources=sorted(set(sources)),
        method=dict(
            name="weighted reciprocal rank fusion",
            k=g.config["rrf_k"],
            weights=g.config["relation_weights"],
            note="Heuristic ranking; no demonstrated relevance improvement. Equal-budget comparison uses original-only successive pages.",
        ),
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("query", nargs="?")
    ap.add_argument("--mode", choices=["cache", "online"], default="cache")
    ap.add_argument("--proxy", default=os.environ.get("ACEMAP_PROXY"))
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    client = Client(args.mode, args.proxy)
    queries = (
        Graph().config["demo_queries"]
        if args.demo
        else [args.query or "reinforcement learning"]
    )
    outputs = []
    for q in queries:
        r = search(q, client)
        outputs.append(r)
        print(q, r["status"], r["metrics"], flush=True)
    path = args.output or ROOT / "outputs/search" / (
        "demo.json" if args.demo else "search.json"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(outputs if args.demo else outputs[0], ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )

    print("结果已保存：", path.resolve())
