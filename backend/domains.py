"""Domain configuration and reproducible CSO 3.5 concept views."""
import csv
import io
import json
import re
import urllib.parse
import zipfile
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOMAINS = {
    "reinforcement_learning": {"label": "强化学习", "root": "reinforcement learning"},
    "data_mining": {"label": "数据挖掘", "root": "data mining"},
}


def norm(value):
    return re.sub(r"\s+", " ", value.lower().replace("_", " ").replace("-", " ")).strip()


def label(uri):
    return urllib.parse.unquote(uri.strip("<>").rsplit("/", 1)[-1]).replace("_", " ")


@lru_cache(maxsize=1)
def ontology():
    """Read original assertions, merge only explicit CSO equivalents."""
    archive = ROOT / "data/CSO.3.5.csv.zip"
    if not archive.exists():
        raise FileNotFoundError("缺少 data/CSO.3.5.csv.zip")
    parent, triples = {}, []

    def find(x):
        parent.setdefault(x, x)
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    with zipfile.ZipFile(archive) as z:
        with z.open("CSO.3.5.csv") as source:
            for s, p, o in csv.reader(io.TextIOWrapper(source, encoding="utf-8")):
                if "/topics/" not in s or "/topics/" not in o:
                    continue
                rel = p.strip("<>").rsplit("#", 1)[-1]
                if rel not in {"superTopicOf", "relatedEquivalent", "preferentialEquivalent"}:
                    continue
                s, o = s.strip("<>"), o.strip("<>")
                find(s); find(o)
                triples.append((s, rel, o))
                if rel in {"relatedEquivalent", "preferentialEquivalent"}:
                    parent[find(s)] = find(o)
    members = {}
    for uri in parent:
        members.setdefault(find(uri), []).append(uri)
    canonical = {}
    aliases = {}
    for group in members.values():
        best = min(group, key=lambda x: ("(" in label(x), len(label(x)), x))
        aliases[best] = sorted({label(x) for x in group})
        for x in group:
            canonical[x] = best
    children = {}
    for s, rel, o in triples:
        if rel == "superTopicOf":
            a, b = canonical[s], canonical[o]
            if a != b:
                children.setdefault(a, set()).add(b)
    return aliases, children


@lru_cache(maxsize=8)
def domain_graph(domain_id):
    if domain_id not in DOMAINS:
        raise ValueError("未知研究领域")
    aliases, children = ontology()
    root_label = DOMAINS[domain_id]["root"]
    roots = [uri for uri, names in aliases.items() if root_label in {norm(n) for n in names}]
    if not roots:
        raise ValueError("CSO 中未找到领域根概念")
    root = roots[0]
    included, queue = {root}, [root]
    for uri in queue:
        for child in sorted(children.get(uri, ())):
            if child not in included:
                included.add(child)
                queue.append(child)
    # Keep the immediate subgraph and descendants, with traceable CSO URIs.
    nodes = []
    for uri in sorted(included):
        names = aliases[uri]
        nodes.append({"id": uri, "label": min(names, key=len), "aliases": names})
    lookup = {norm(name): node for node in nodes for name in node["aliases"]}
    return {"root": root, "nodes": nodes, "children": children, "lookup": lookup}


def concepts(domain_id):
    graph = domain_graph(domain_id)
    return [{"id": n["id"], "label": n["label"]} for n in sorted(graph["nodes"], key=lambda x: x["label"])]


def topic_tree(domain_id):
    """CSO hierarchy for browsing; a paper can match several topics."""
    graph = domain_graph(domain_id)
    included = {node["id"] for node in graph["nodes"]}
    names = {node["id"]: node["label"] for node in graph["nodes"]}
    return {"root": graph["root"], "nodes": [
        {"id": node["id"], "label": node["label"],
         "children": sorted((child for child in graph["children"].get(node["id"], ())
                             if child in included), key=lambda child: names[child])}
        for node in graph["nodes"]]}


def expansion(domain_id, query, max_terms=3):
    graph = domain_graph(domain_id)
    match = graph["lookup"].get(norm(query))
    if not match:
        return {"concept": None, "terms": [], "reason": "查询未匹配当前 CSO 领域子图"}
    uri = match["id"]
    terms = [name for name in match["aliases"] if norm(name) != norm(query)]
    children = sorted(graph["children"].get(uri, ()), key=lambda x: (-len(graph["children"].get(x, ())), label(x)))
    terms += [label(child) for child in children[:max_terms]]
    return {"concept": match["label"], "terms": list(dict.fromkeys(terms))[:max_terms], "reason": "CSO 等价标签和直接下位主题"}


def map_paper(paper, domain_id):
    """Conservative phrase matching; parent concept is not inferred from child."""
    graph = domain_graph(domain_id)
    text = norm(paper.get("title", "") + " " + paper.get("abstract", ""))
    matches = []
    for node in graph["nodes"]:
        for name in node["aliases"]:
            phrase = norm(name)
            if len(phrase) > 4 and re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", text):
                matches.append(node["id"])
                break
    return matches
