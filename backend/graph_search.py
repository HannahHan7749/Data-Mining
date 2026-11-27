"""CSO extraction and deterministic, provenance-preserving one-hop expansion."""

import csv
import io
import json
import zipfile
import hashlib
import re
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSO_URL = "https://cso.kmi.open.ac.uk/download/version-3.5/CSO.3.5.csv.zip"


def norm(s):
    return re.sub(r"\s+", " ", s.lower().replace("_", " ").replace("-", " ")).strip()


def topic(uri):
    return uri.strip("<>").startswith(
        ("https://cso.kmi.open.ac.uk/topics/", "http://cso.kmi.open.ac.uk/topics/")
    )


def label(uri):
    return urllib.parse.unquote(uri.strip("<>").rsplit("/", 1)[-1]).replace("_", " ")


def build():
    archive = ROOT / "data/CSO.3.5.csv.zip"
    raw = archive.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows = list(csv.reader(io.StringIO(z.read("CSO.3.5.csv").decode("utf-8"))))
    triples = []
    parent = {}
    prefs = {}

    def find(x):
        parent.setdefault(x, x)
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    for line, (s, p, o) in enumerate(rows, 1):
        if not (topic(s) and topic(o)):
            continue
        rel = p.strip("<>").rsplit("#", 1)[-1]
        if rel not in {
            "superTopicOf",
            "relatedEquivalent",
            "preferentialEquivalent",
            "contributesTo",
        }:
            continue
        s, o = s.strip("<>"), o.strip("<>")
        find(s)
        find(o)
        triples.append(dict(subject=s, relation=rel, object=o, source_line=line))
        if rel in {"relatedEquivalent", "preferentialEquivalent"}:
            parent[find(s)] = find(o)
        if rel == "preferentialEquivalent":
            prefs[o] = prefs.get(o, 0) + 1
    groups = {}
    for n in parent:
        groups.setdefault(find(n), []).append(n)
    canonical = {}
    for group in groups.values():
        best = min(
            group, key=lambda n: (-prefs.get(n, 0), "(" in label(n), len(label(n)), n)
        )
        for n in group:
            canonical[n] = best
    children = {}
    for t in triples:
        if t["relation"] == "superTopicOf":
            a, b = canonical[t["subject"]], canonical[t["object"]]
            if a != b:
                children.setdefault(a, set()).add(b)
    root = next(n for n in canonical.values() if label(n) == "reinforcement learning")
    included = {root}
    todo = [root]
    while todo:
        for child in children.get(todo.pop(), []):
            if child not in included:
                included.add(child)
                todo.append(child)
    nodes = []
    for n in sorted(included):
        aliases = sorted(k for k, v in canonical.items() if v == n)
        nodes.append(
            dict(
                id=n,
                label=label(n),
                aliases=[dict(id=a, label=label(a)) for a in aliases],
            )
        )
    edges = []
    for t in triples:
        a, b = canonical[t["subject"]], canonical[t["object"]]
        if a in included and b in included:
            edges.append({**t, "canonical_subject": a, "canonical_object": b})
    result = dict(
        source=CSO_URL,
        version="3.5",
        license="CC BY 4.0",
        license_source="https://cso.kmi.open.ac.uk/faq",
        attribution="Computer Science Ontology (CSO), Knowledge Media Institute, The Open University; Salatino et al.",
        archive_sha256=hashlib.sha256(raw).hexdigest(),
        source_csv="CSO.3.5.csv",
        source_triples=len(rows),
        root=root,
        nodes=nodes,
        edges=edges,
        interpretation="superTopicOf follows CSO asserted broader-to-narrower direction; relatedEquivalent/preferentialEquivalent define alias groups. Assertions are not guaranteed error-free.",
    )
    path = ROOT / "data/rl_subgraph.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


class Graph:
    def __init__(self, path=None, config=None):
        self.data = json.loads((path or ROOT / "data/rl_subgraph.json").read_text(encoding="utf-8"))
        self.config = config or json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
        self.nodes = {n["id"]: n for n in self.data["nodes"]}
        self.lookup = {}
        for n in self.nodes.values():
            for a in n["aliases"]:
                self.lookup.setdefault(norm(a["label"]), set()).add(n["id"])
        # Derive input abbreviations only from explicit parenthetical CSO labels.
        # These are application aliases, not newly asserted CSO triples.
        self.abbreviations = {}
        for n in self.nodes.values():
            for a in n["aliases"]:
                match = re.search(r"\(([a-zA-Z]{2,10})\)$", a["label"])
                if match:
                    short = norm(match.group(1))
                    self.abbreviations.setdefault(short, []).append(
                        dict(
                            concept_id=n["id"],
                            source_label=a["label"],
                            source_uri=a["id"],
                        )
                    )
        self.children = {}
        self.proof = {}
        for e in self.data["edges"]:
            a, b = e["canonical_subject"], e["canonical_object"]
            if e["relation"] == "superTopicOf" and a != b:
                self.children.setdefault(a, set()).add(b)
                self.proof.setdefault((a, b), []).append(e)

    def plan(self, query):
        query = query.strip()
        input_query = query
        normalization = None
        matches = self.lookup.get(norm(query), set())
        if not matches:
            derived = self.abbreviations.get(norm(query), [])
            ids = {a["concept_id"] for a in derived}
            if len(ids) == 1:
                n = next(iter(ids))
                query = self.nodes[n]["label"]
                matches = {n}
                normalization = dict(
                    input=input_query,
                    search_term=query,
                    kind="abbreviation derived from CSO parenthetical label",
                    evidence=derived,
                )
            elif ids:
                matches = ids
        result = dict(
            query=input_query,
            search_query=query,
            normalization=normalization,
            aliases=[],
            concept=None,
            expansions=[],
            excluded=[],
            status="unmapped",
            policy="Graph-confirmed equivalent labels first; then direct children by descending child degree and alphabetical tie-break. At most 3. No parent/contributesTo/two-hop expansion.",
        )
        if len(matches) != 1:
            result["status"] = "ambiguous" if matches else "unmapped"
            result["no_expansion_reason"] = (
                "输入对应多个图谱概念，暂未扩展。"
                if matches
                else "当前强化学习子图未收录此输入，已保留原词检索。"
            )
            return result
        n = next(iter(matches))
        result.update(concept=self.nodes[n]["label"], concept_id=n, status="matched")
        result["aliases"] = [
            dict(term=a["label"], kind="CSO label", source_uri=a["id"])
            for a in self.nodes[n]["aliases"]
        ]
        for short, proof in self.abbreviations.items():
            if {a["concept_id"] for a in proof} == {n}:
                result["aliases"].append(
                    dict(
                        term=short.upper(),
                        kind="derived input abbreviation",
                        source_label=proof[0]["source_label"],
                        source_uri=proof[0]["source_uri"],
                    )
                )
        candidates = []
        for a in self.nodes[n]["aliases"]:
            if norm(a["label"]) != norm(query):
                proof = [
                    e
                    for e in self.data["edges"]
                    if e["relation"] in {"relatedEquivalent", "preferentialEquivalent"}
                    and e["canonical_subject"] == n
                    and e["canonical_object"] == n
                    and e["subject"] != e["object"]
                ]
                if proof:
                    candidates.append(
                        dict(
                            term=a["label"],
                            relation="relatedEquivalent",
                            degree=0,
                            evidence=proof,
                        )
                    )
        for c in self.children.get(n, []):
            candidates.append(
                dict(
                    term=self.nodes[c]["label"],
                    relation="superTopicOf",
                    degree=len(self.children.get(c, [])),
                    evidence=self.proof[n, c],
                )
            )
        seen = {norm(query)}
        deny = {norm(x) for x in self.config["excluded_expansions"]}
        for c in sorted(
            candidates,
            key=lambda c: (
                c["relation"] != "relatedEquivalent",
                -c["degree"],
                c["term"],
            ),
        ):
            t = norm(c["term"])
            reason = None
            if t in seen:
                reason = "duplicate normalized term"
            elif t in deny and (
                n == self.data["root"] or len(self.children.get(n, [])) > 1
            ):
                reason = "generic term excluded for broad/multiple-child expansion"
            elif re.sub(r"\s*\([^)]*\)", "", t) == norm(query):
                reason = "decorative parenthetical alias"
            elif re.search(
                r"\b(reinforcement learning|q learning) (techniques?|approach|agents?|methods?|algorithms?)$",
                t,
            ):
                reason = "generic/redundant phrase"
            elif len(result["expansions"]) >= self.config["max_expansions"]:
                reason = "expansion budget"
            if reason:
                result["excluded"].append({**c, "reason": reason})
                continue
            seen.add(t)
            c["weight"] = self.config["relation_weights"][c["relation"]]
            result["expansions"].append(c)
        result["no_expansion_reason"] = (
            (
                "候选概念均被筛选规则排除，可展开查看原因。"
                if result["excluded"]
                else "当前子图中没有可用于扩展的等价名称或直接下位概念。"
            )
            if not result["expansions"]
            else None
        )
        return result


if __name__ == "__main__":
    d = build()
    g = Graph()
    print("Canonical nodes:", len(d["nodes"]), "source edges:", len(d["edges"]))
    for q in g.config["demo_queries"]:
        print(q, "=>", [(e["term"], e["relation"]) for e in g.plan(q)["expansions"]])
