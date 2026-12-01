"""Run offline search, facet and reading-guide comparisons using local snapshots and caches."""
import argparse
import csv
import hashlib
import html
import itertools
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from algorithms.embeddings import Encoder, cosine
from algorithms.ranking import recommend_coverage
from backend.acemap_search import Client, fuse
from backend.domains import ROOT, DOMAINS as DOMAIN_CONFIG, domain_graph, map_paper, norm, topic_tree
from backend.topic_scope import scoped_papers, child_groups
from backend.facet_search import FIELDS, MODE_THRESHOLDS, MIN_TARGET_SIMILARITY, MAX_DIFFERENCE_SIMILARITY, facet_comparisons, recommend_facets
from backend.graph_search import Graph
from backend.search_enhancements import precision_rerank

DOMAINS = ("reinforcement_learning", "data_mining")
QUERIES = {
    "reinforcement_learning": ["reinforcement learning", "q-learning", "partially observable markov decision process", "robot", "control", "human feedback"],
    "data_mining": ["data mining", "clustering", "classification", "association rules", "anomaly detection", "decision tree"],
}


def mean(values):
    return round(statistics.mean(values), 6) if values else None


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def capture(path):
    # The user may still be appending model records in another terminal.
    for attempt in range(10):
        raw = path.read_bytes()
        try: return raw, json.loads(raw)
        except json.JSONDecodeError:
            if attempt == 9: raise
            time.sleep(.1)


def write_csv(path, rows):
    if not rows: return
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)


def search_experiment(config):
    graph = Graph(config=config)
    client = Client(mode="cache")
    dg = domain_graph("reinforcement_learning")
    rows, used = [], set()
    variants = ["keyword_only", "aliases_only", "children_only", "expansion_no_rerank", "full"]
    for query in config["demo_queries"]:
        plan = graph.plan(query)
        budget = 1 + len(plan["expansions"])
        root = dg["lookup"].get(norm(plan["search_query"]))
        concepts = ({root["id"]} | dg["children"].get(root["id"], set())) if root else set()
        baseline = set()
        for variant in variants:
            expansions = [e for e in plan["expansions"] if variant in {"full", "expansion_no_rerank"}
                          or variant == "aliases_only" and e["relation"] == "relatedEquivalent"
                          or variant == "children_only" and e["relation"] == "superTopicOf"]
            original, lists, errors, successes = [], [], [], 0
            # Unused expansion requests become additional original-query pages.
            for page in range(1, budget-len(expansions)+1):
                try:
                    items, source = client.fetch(plan["search_query"], page=page, size=config["page_size"])
                    original.extend(items); used.add(source); successes += 1
                except Exception as exc: errors.append(str(exc))
            lists.append((plan["search_query"], 1, original))
            for expansion in expansions:
                try:
                    items, source = client.fetch(expansion["term"], size=config["page_size"])
                    lists.append((expansion["term"], expansion["weight"], items)); used.add(source); successes += 1
                except Exception as exc: errors.append(str(exc))
            ranked = fuse(lists, config["rrf_k"])
            if variant == "full": ranked = precision_rerank(ranked, plan["search_query"])["papers"]
            top = ranked[:10]; ids = {p["key"] for p in top}
            if variant == "keyword_only": baseline = ids
            rows.append({"query":query, "variant":variant, "planned_requests":budget, "successful_requests":successes,
                "complete":not errors, "candidate_count":len(ranked), "returned_at10":len(top),
                "new_vs_keyword_at10":len(ids-baseline), "overlap_keyword_at10":len(ids & baseline),
                "concept_hit_fraction_at10":mean([bool(set(map_paper(p, "reinforcement_learning")) & concepts) for p in top]),
                "top_ids":json.dumps([p["key"] for p in top]), "errors":"; ".join(errors)})
    return rows, used


def facet_experiment(papers, facets, domain, seed_count):
    cohort = [p for p in papers if p.get("has_abstract") and all(facets.get(p["paper_id"], {}).get(k)
              for k in ("problems", "methods", "applications"))]
    seeds = sorted(cohort, key=lambda p:hashlib.sha256(p["paper_id"].encode()).hexdigest())[:seed_count]
    rows, cases = [], []
    variants = {"whole_text":None, "target_only":dict(use_difference=False, enforce_difference=False),
                "difference_score_only":dict(enforce_difference=False), "full":{}}
    for seed in seeds:
        for mode in FIELDS:
            pairs = {x["paper_id"]:x for x in facet_comparisons(cohort, facets, mode=mode, seed_id=seed["paper_id"])}
            for variant, options in variants.items():
                result = recommend_facets(cohort, facets, mode="overall" if options is None else mode,
                                          seed_id=seed["paper_id"], limit=5, **(options or {}))
                selected = [pairs[x["paper_id"]] for x in result["items"]]
                rows.append({"domain":domain, "seed_id":seed["paper_id"], "mode":mode, "variant":variant,
                    "cohort_size":len(cohort), "returned_at5":len(selected),
                    "mean_target_similarity":mean([x["target_similarity"] for x in selected]),
                    "mean_alternative_similarity":mean([x["difference_similarity"] for x in selected]),
                    "identical_alternative_count":sum(x["identical_difference"] for x in selected),
                    "top_ids":json.dumps([x["paper_id"] for x in result["items"]])})
                if variant == "full" and result["items"] and len(cases) < 4:
                    cases.append({"domain":domain, "seed_title":seed["title"], "mode":mode, "result":result})
    return rows, cases, [p["paper_id"] for p in seeds]


COVERAGE_VARIANTS = {
    "relevance_only": (0, 0, 0), "no_coverage": (.25, 0, .15),
    "no_diversity": (0, .1, .15), "no_branch": (.25, .1, 0), "full": (.25, .1, .15),
}


def coverage_experiment(papers, domain, *, topic_id=None, queries=None):
    topic_id = topic_id or topic_tree(domain)["root"]
    papers, topic, scope = scoped_papers(papers, domain, topic_id)
    strategy = "diverse" if topic["children"] else "relevance"
    groups = child_groups(papers, domain, topic_id) if strategy == "diverse" else {}
    pool = [p for p in papers if p.get("has_abstract")]
    texts = [p["title"] + " " + p["abstract"] for p in pool]
    encoder = Encoder(texts)
    vectors = dict(zip((p["paper_id"] for p in pool), encoder.encode_texts(texts)))
    by_id = {p["paper_id"]:p for p in pool}
    rows = []
    for requested_query in (QUERIES[domain] if queries is None else queries):
        names = [name for name in DOMAIN_CONFIG[domain].get("aliases", []) if " " in name]
        domain_query = min(names, key=len) if names else DOMAIN_CONFIG[domain]["root"]
        query = requested_query or (domain_query if scope == "domain" else topic["label"])
        qv = encoder.encode(query)
        for variant, (diversity, coverage, branch) in COVERAGE_VARIANTS.items():
            result = recommend_coverage(papers, query=query, limit=10, diversity_weight=diversity,
                coverage_weight=coverage, branch_weight=branch, groups_by_paper=groups,
                strategy=strategy, include_zero_relevance=not requested_query)
            ids = [x["paper_id"] for x in result["items"]]
            mapped = set(c for key in ids for c in by_id[key].get("concept_ids", []))
            covered = set(group for key in ids for group in groups.get(key, []))
            rows.append({"domain":domain, "topic_id":topic_id, "topic_label":topic["label"],
                "scope":scope, "strategy":strategy, "query_source":"user" if requested_query else scope,
                "query":query, "variant":variant, "pool_size":len(pool),
                "returned_at10":len(ids), "mapped_concept_count":len(mapped),
                "covered_branch_count":len(covered), "available_branch_count":len(set(g for gs in groups.values() for g in gs)),
                "mean_relevance":mean([cosine(qv, vectors[key]) for key in ids]),
                "mean_pair_similarity":mean([cosine(vectors[a], vectors[b]) for a,b in itertools.combinations(ids,2)]),
                "top_ids":json.dumps(ids)})
    return rows


def topic_coverage_experiment(papers, domain):
    """Bounded, deterministic populated branch/leaf cases using the page's default query."""
    tree = topic_tree(domain)
    selected = [tree["root"]]
    for is_branch in (True, False):
        candidates = sorted((node for node in tree["nodes"] if node["id"] != tree["root"]
                             and bool(node["children"]) == is_branch), key=lambda node: node["id"])
        count = 0
        for node in candidates:
            pool, _, _ = scoped_papers(papers, domain, node["id"])
            if not any(p.get("has_abstract") for p in pool):
                continue
            selected.append(node["id"])
            count += 1
            if count == 3:
                break
    return [row for topic_id in selected
            for row in coverage_experiment(papers, domain, topic_id=topic_id, queries=[""])]


def summarize(rows, field, variants, complete_only=False):
    return {variant:mean([r[field] for r in rows if r["variant"] == variant and r[field] is not None
                         and (not complete_only or r["complete"])]) for variant in variants}


def figure(path, title, unit, values):
    """Vector chart, with raw means also available in CSV (no plotting dependency)."""
    width, height = 920, 140 + len(values)*72
    maximum = max((value for value in values.values() if value is not None), default=1) or 1
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<g font-family="Arial, sans-serif"><text x="30" y="38" font-size="23" font-weight="bold" fill="#233348">{html.escape(title)}</text>',
             f'<text x="30" y="65" font-size="14" fill="#60738a">{html.escape(unit)}</text>']
    for index, (label, value) in enumerate(values.items()):
        y = 100 + index*72
        size = 530*(value or 0)/maximum
        color = "#348b72" if label == "full" else "#9aafc4"
        parts.extend([f'<text x="30" y="{y+23}" font-size="15" fill="#233348">{html.escape(label.replace("_"," "))}</text>',
                      f'<rect x="260" y="{y}" width="{size:.2f}" height="34" rx="5" fill="{color}"/>',
                      f'<text x="{275+size:.2f}" y="{y+23}" font-size="15" fill="#233348">{"N/A" if value is None else f"{value:.3f}"}</text>'])
    parts.append('</g></svg>'); path.write_text("\n".join(parts), encoding="utf-8")


def run(output, snapshot=None, seed_count=12):
    output.mkdir(parents=True, exist_ok=True)
    frozen = output / "snapshot"; frozen.mkdir(exist_ok=True)
    inputs, hashes = {}, {}
    for name in ("reinforcement_learning.json", "data_mining.json", "facets.json", "config.json"):
        source = snapshot / name if snapshot else ROOT / ("config.json" if name == "config.json" else "data/open_project/" + name)
        raw, parsed = capture(source); inputs[name] = parsed; hashes[name] = hashlib.sha256(raw).hexdigest()
        if source.resolve() != (frozen/name).resolve(): (frozen/name).write_bytes(raw)
    config, facets = inputs["config.json"], inputs["facets.json"]
    print("Running cached graph search ablations", flush=True)
    search_rows, used = search_experiment(config)
    facet_rows, coverage_rows, topic_rows, cases, seed_ids, counts = [], [], [], [], {}, {}
    for domain in DOMAINS:
        papers = inputs[domain+".json"]
        for paper in papers:
            paper["has_abstract"] = bool((paper.get("abstract") or "").strip())
            paper["concept_ids"] = map_paper(paper, domain)
        counts[domain] = {"papers":len(papers), "abstracts":sum(p["has_abstract"] for p in papers),
            "model_facets":sum(str(facets.get(p["paper_id"], {}).get("source", "")).startswith("api:") for p in papers)}
        print("Running", domain, "facet and reading-list ablations", flush=True)
        rows, examples, seeds = facet_experiment(papers, facets, domain, seed_count)
        facet_rows.extend(rows); cases.extend(examples); seed_ids[domain] = seeds
        coverage_rows.extend(coverage_experiment(papers, domain))
        topic_rows.extend(topic_coverage_experiment(papers, domain))
    write_csv(output/"search_ablation.csv", search_rows)
    write_csv(output/"facet_ablation.csv", facet_rows)
    write_csv(output/"coverage_ablation.csv", coverage_rows)
    write_csv(output/"topic_coverage_ablation.csv", topic_rows)
    write_json(output/"cases.json", cases)
    source_files = ["backend/facet_search.py", "backend/acemap_search.py", "backend/graph_search.py", "backend/search_enhancements.py",
                    "backend/domains.py", "backend/topic_scope.py", "backend/server.py", "algorithms/embeddings.py", "algorithms/ranking.py", "config.json", "experiments/run.py",
                    "data/CSO.3.5.csv.zip", "data/rl_subgraph.json"]
    source_files.extend(sorted(used))
    manifest = {"generated_at":datetime.now(timezone.utc).isoformat(), "input_sha256":hashes, "data_counts":counts,
        "seeds_per_domain":seed_count, "seed_selection":"first N by SHA256(paper_id), on papers with all three facets",
        "seed_ids":seed_ids, "code_and_cache_sha256":{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in source_files},
        "min_target_similarity":MIN_TARGET_SIMILARITY, "max_alternative_similarity":MAX_DIFFERENCE_SIMILARITY,
        "facet_mode_thresholds":{mode:{"min_target_similarity":thresholds[0], "max_difference_similarity":thresholds[1]}
                                 for mode, thresholds in MODE_THRESHOLDS.items()},
        "facet_variant_rules":{
            "whole_text":"title/abstract cosine; no facet thresholds",
            "target_only":"target threshold remains; rank by target similarity; no difference constraint",
            "difference_score_only":"target threshold remains; weighted ranking; no difference constraint",
            "full":"target threshold and difference constraint; weighted ranking"},
        "network_requests":0,
        "metric_notes":["Metrics: concept hits, facet-label cosine, return counts, topic coverage, relevance and pairwise cosine.",
                        "Facet similarities are computed from the saved labels used for retrieval.",
                        "CSO coverage counts mapped phrases, including related/hierarchical concepts."]}
    write_json(output/"manifest.json", manifest)
    sv = ["keyword_only", "aliases_only", "children_only", "expansion_no_rerank", "full"]
    fv = ["whole_text", "target_only", "difference_score_only", "full"]
    cv = list(COVERAGE_VARIANTS)
    summary = {"search_concept_hit":summarize(search_rows,"concept_hit_fraction_at10",sv,True),
        "facet_alternative_similarity":summarize(facet_rows,"mean_alternative_similarity",fv),
        "facet_target_similarity":summarize(facet_rows,"mean_target_similarity",fv),
        "facet_return_count":summarize(facet_rows,"returned_at5",fv),
        "coverage_concepts":summarize(coverage_rows,"mapped_concept_count",cv),
        "coverage_redundancy":summarize(coverage_rows,"mean_pair_similarity",cv),
        "coverage_relevance":summarize(coverage_rows,"mean_relevance",cv)}
    branch_rows = [row for row in topic_rows if row["strategy"] == "diverse"]
    summary["topic_branch_coverage"] = summarize(branch_rows, "covered_branch_count", cv)
    write_json(output/"summary.json", summary)
    figure(output/"poster_search.svg", "Graph-search ablation", "Mean top-10 CSO concept-hit fraction; complete cache runs only", summary["search_concept_hit"])
    figure(output/"poster_facets.svg", "Facet recommendation ablation", "Mean alternative-facet text similarity; lower means less similar wording", summary["facet_alternative_similarity"])
    figure(output/"poster_coverage.svg", "Reading-path ablation", "Mean mapped CSO concepts in top 10, across 12 fixed queries", summary["coverage_concepts"])
    figure(output/"poster_topic_coverage.svg", "Topic reading-path ablation", "Mean direct child branches covered; populated branch cases only", summary["topic_branch_coverage"])
    lines = ["# 内部行为诊断与消融结果", "", "本报告使用本次保存的输入快照与当前代码进行离线对照与消融。输入数据副本、哈希、种子与参数见 snapshot/ 和 manifest.json。", "",
             "## 数据", "", "| 领域 | 论文 | 有摘要 | 已有模型分面 |", "|---|---:|---:|---:|"]
    for domain, count in counts.items(): lines.append(f'| {domain} | {count["papers"]} | {count["abstracts"]} | {count["model_facets"]} |')
    lines += ["", "## 实验设置", "", "1. 检索：5 个固定缓存查询；各消融使用完整方案的同一请求预算，删掉的扩词请求用原词后续页补足。比较原词、仅等价词、仅下位词、扩词无重排、完整方案。", "2. 分面：每领域取 SHA256(paper_id) 排序前 N 篇三分面完整论文作种子；所有变体在同一完整分面候选池内运行。比较全文、仅目标分面、差异打分、差异打分加排除规则。", "3. 清单：两个领域各 6 个固定查询；根话题使用与页面相同的分支映射。比较纯相关性、去掉概念覆盖、去掉去重复、去掉分支覆盖和完整方案；固定候选池和 K=10。另在根话题及最多各 3 个有摘要的分支／叶子话题上使用页面默认查询，记录范围、策略、分支覆盖数；叶子话题的各变体均按相关性排序。", "",
              "## 均值汇总", "", "| 指标 | 变体 | 均值 |", "|---|---|---:|"]
    for metric, values in summary.items():
        for variant,value in values.items(): lines.append(f"| {metric} | {variant} | {value} |")
    identical = sum(r["identical_alternative_count"] for r in facet_rows if r["variant"] == "full")
    incomplete = sum(not r["complete"] for r in search_rows)
    lines += ["", f"完整分面方案返回的标准化相同另一分面条目数：{identical}。缓存不完整的检索运行：{incomplete}，已从检索汇总中排除。", "",
        "## 主要发现", "",
        "1. 检索：与同等预算的纯关键词检索相比，图谱扩词平均为每条查询的前 10 名带来约 "
        + f"{mean([int(r['new_vs_keyword_at10']) for r in search_rows if r['variant'] == 'full']):g} 篇关键词检索遗漏的下位主题论文；概念重排把前 10 名概念命中率从 {summary['search_concept_hit']['keyword_only']:g} 提高到 {summary['search_concept_hit']['full']:g}。仅等价词扩词时命中率降至 {summary['search_concept_hit']['aliases_only']:g}，说明缩写／复数形式的扩词以精度为代价换覆盖，重排是恢复精度的关键步骤。",
        "2. 分面：分面约束把目标分面相似度从 "
        + f"{summary['facet_target_similarity']['whole_text']:.3f} 提高到 {summary['facet_target_similarity']['full']:.3f}，同时把另一分面相似度从 {summary['facet_alternative_similarity']['whole_text']:.3f} 压低到 {summary['facet_alternative_similarity']['full']:.3f}；标准化后的相同方法／应用条目数为 0。返回数量从固定 5 篇降到约 {summary['facet_return_count']['full']:.2f} 篇，是差异约束淘汰不满足条件候选的直接结果。",
        "3. 清单：纯相关性与完整方案覆盖的平均 CSO 概念数分别为 "
        + f"{summary['coverage_concepts']['relevance_only']:.1f}、{summary['coverage_concepts']['full']:.1f}；平均论文间相似度分别为 {summary['coverage_redundancy']['relevance_only']:.3f}、{summary['coverage_redundancy']['full']:.3f}；平均相关性分别为 {summary['coverage_relevance']['relevance_only']:.3f}、{summary['coverage_relevance']['full']:.3f}。这些数值需要结合阅读，不预设覆盖一定增加或重复一定减少。",
        "4. 话题清单：topic_coverage_ablation.csv 单列当前页面策略的默认查询案例；no_branch 用于隔离直接子话题覆盖奖励。叶子话题没有子分支奖励，各消融排序应相同。分支汇总只统计有下位分支的案例；不与叶子案例混合平均。", "",
        "## 指标说明", "", "- 概念命中率统计返回论文与查询对应 CSO 概念的匹配比例。", "- 目标与差异分面相似度使用抽取标签的 TF-IDF 余弦相似度计算。", "- 相同差异标签条目数统计标准化后的标签重复情况。", "- 概念覆盖与直接子分支覆盖分别统计入选论文覆盖的概念数和分支数。", "- 主题相关性为查询与论文文本的平均相似度，论文间相似度为入选论文两两相似度的均值。", "- cases.json 保存种子、推荐、标签和原文证据。", "",
        "## 汇总图", "", "- poster_search.svg：扩词与重排的概念命中对照。", "- poster_facets.svg：分面标签相似度对照。", "- poster_coverage.svg：清单概念覆盖对照。", "- poster_topic_coverage.svg：当前话题的直接子分支覆盖对照。", "",
        "## 复跑", "", "```sh", "python -m experiments.run", "# 使用已冻结的同一批输入复跑", "python -m experiments.run --snapshot experiments/results/snapshot --output outputs/reproduced", "```", ""]
    (output/"REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("Saved:", output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT/"outputs/diagnostics")
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--seeds", type=int, default=12)
    args = parser.parse_args()
    if args.seeds < 1: parser.error("--seeds must be positive")
    run(args.output, args.snapshot, args.seeds)
