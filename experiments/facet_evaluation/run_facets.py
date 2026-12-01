"""Build the fixed CSFCube score cache and evaluate ablation and sensitivity."""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, quantiles


ROOT = Path(__file__).resolve().parent
PROJECT_COMMIT = "c8ffae54d159dd79827debd4f870a92ef3fdc68f"
DATA_COMMIT = "7ffe012c1d92c470f185fc086086caf5b8e05ef3"
QUERY_IDS = ("1791179", "189897839", "1936997", "52194540", "929877")
EXPECTED_POOL = (90, 112, 80, 90, 94)
EXPECTED_POS = (5, 11, 5, 26, 6)
INPUTS = (
    "test-pid2anns-csfcube-background.json",
    "test-pid2anns-csfcube-method.json",
    "abstracts-csfcube-preds.jsonl",
    "queries-release.csv",
    "ann_guidelines.pdf",
)
TOP_K = 5
PRODUCT_DEFAULT = (0.4, 0.8, 0.7)
GUIDE_SWEEPS = {
    "s_min": (0.3, 0.4, 0.5),
    "d_max": (0.7, 0.8, 0.9),
    "alpha": (0.5, 0.7, 0.9, 1.0),
}
TARGET_PERCENTILES = (80, 90, 95)
METHOD_PERCENTILES = (50, 75, 90)


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, contents):
    path.write_text(json.dumps(contents, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def label_map(path):
    return {
        str(query): {str(candidate): rating for candidate, rating in
                     zip(row["cands"], row["relevance_adju"], strict=True)}
        for query, row in json.loads(path.read_text(encoding="utf-8")).items()
    }


def adapt(record):
    abstract = record["abstract"]
    tagged = list(zip(abstract, record["pred_labels"], strict=True))
    return {
        "title": record["title"],
        "abstract": " ".join(abstract),
        "problems": [sentence.strip() for sentence, tag in tagged
                     if tag in {"background_label", "objective_label"} and sentence.strip()],
        "methods": [sentence.strip() for sentence, tag in tagged
                    if tag == "method_label" and sentence.strip()],
    }


def is_positive(row, method_max):
    return row["background_rating"] >= 2 and row["method_rating"] <= method_max


def use_project(project):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(project), *args], text=True).strip()

    if git("rev-parse", "HEAD") != PROJECT_COMMIT or git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError(f"Use a clean checkout of the recorded project commit {PROJECT_COMMIT}.")

    sys.path.insert(0, str(project))


def read_representations(path, ids):
    representations = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            paper_id = str(record["paper_id"])
            if paper_id in ids:
                if paper_id in representations:
                    raise ValueError(f"Duplicate abstract record for {paper_id}.")
                representations[paper_id] = adapt(record)
    if ids != representations.keys():
        raise ValueError("A candidate or query is absent from the abstract release.")
    return representations


def adapt_pool(paper_ids, representations):
    papers = [
        {"paper_id": pid, "has_abstract": bool(representations[pid]["abstract"]),
         "title": representations[pid]["title"], "abstract": representations[pid]["abstract"]}
        for pid in paper_ids
    ]
    facets = {
        pid: {field: [{"label": text} for text in representations[pid][field]]
              for field in ("problems", "methods")}
        for pid in paper_ids
    }
    return papers, facets


def prepare(project, data):
    use_project(project)
    from backend.facet_search import MIN_TARGET_SIMILARITY, MAX_DIFFERENCE_SIMILARITY
    from backend.facet_search import facet_comparisons, recommend_facets

    if PRODUCT_DEFAULT[:2] != (MIN_TARGET_SIMILARITY, MAX_DIFFERENCE_SIMILARITY):
        raise ValueError("The baseline thresholds differ from the evaluation protocol.")

    manifest = {
        "project": {"repository": "https://github.com/HannahHan7749/Data-Mining",
                    "commit": PROJECT_COMMIT, "git_status_porcelain": ""},
        "dataset": {"repository": "https://github.com/iesl/CSFCube", "commit": DATA_COMMIT,
                    "sha256": {name: hashlib.sha256((data / name).read_bytes()).hexdigest()
                               for name in INPUTS}},
        "queries": QUERY_IDS,
        "k": TOP_K,
        "versions": {"python": sys.version.split()[0]},
        "default": dict(zip(GUIDE_SWEEPS, PRODUCT_DEFAULT, strict=True)),
        "sweeps": GUIDE_SWEEPS,
        "relevance": {"background_min": 2, "main_method_max": 1, "strict_method_max": 0},
        "missing_facets": "Exclude candidates missing background/objective or method sentences, once for all configurations.",
        "tiebreak": "Lexicographic paper_id, after rounding scores to 6 decimals as in the project.",
    }

    background = label_map(data / INPUTS[0])
    methods = label_map(data / INPUTS[1])
    if sorted(background.keys() & methods.keys()) != list(QUERY_IDS):
        raise ValueError("Unexpected intersection of annotated queries.")
    with (data / INPUTS[3]).open(encoding="utf-8", newline="") as stream:
        query_facets = {(row["pid"], row["facet"]) for row in csv.DictReader(stream)}
    if any((query, facet) not in query_facets for query in QUERY_IDS for facet in ("background", "method")):
        raise ValueError("An annotated query/facet pair is missing from the query release.")
    shared = {query: sorted(background[query].keys() & methods[query].keys()) for query in QUERY_IDS}
    if any(query in shared[query] for query in QUERY_IDS):
        raise ValueError("A query appeared among its own candidates.")
    ids = set(QUERY_IDS).union(*shared.values())
    if len(ids) != 509:
        raise ValueError("Unexpected number of papers in the evaluation pool.")
    representations = read_representations(data / INPUTS[2], ids)
    if any(not representations[q][field] for q in QUERY_IDS for field in ("problems", "methods")):
        raise ValueError("A query lacks an essential facet.")

    audit = []
    pools = defaultdict(list)
    for query in QUERY_IDS:
        for candidate in shared[query]:
            doc = representations[candidate]
            row = {
                "query_id": query, "paper_id": candidate,
                "background_rating": background[query][candidate],
                "method_rating": methods[query][candidate],
                "missing_background": int(not doc["problems"]),
                "missing_method": int(not doc["methods"]),
            }
            row["included"] = int(not (row["missing_background"] or row["missing_method"]))
            audit.append(row)
            if row["included"]:
                pools[query].append(row)
    if (len(audit), sum(is_positive(r, 1) for r in audit), sum(is_positive(r, 0) for r in audit)) != (520, 56, 41):
        raise ValueError("Unfiltered pair counts differ from the protocol.")
    if (tuple(len(pools[q]) for q in QUERY_IDS) != EXPECTED_POOL or
            tuple(sum(is_positive(r, 1) for r in pools[q]) for q in QUERY_IDS) != EXPECTED_POS):
        raise ValueError("Usable pool or positive counts differ from the protocol.")

    write_json(ROOT / "facet_representations.json", dict(sorted(representations.items())))
    write_csv(ROOT / "facet_pool.csv", audit)

    scores = []
    for query in QUERY_IDS:
        candidates = pools[query]
        paper_ids = [query] + [r["paper_id"] for r in candidates]
        papers, facets = adapt_pool(paper_ids, representations)
        comparisons = {
            row["paper_id"]: row
            for row in facet_comparisons(papers, facets, mode="other_methods", seed_id=query)
        }
        if set(comparisons) != set(paper_ids[1:]):
            raise ValueError(f"The project comparator changed the fixed candidate pool for {query}.")

        # The product's overall entry point fits the whole pool and ranks positive cosines.
        overall = recommend_facets(papers, facets, mode="overall", seed_id=query, limit=len(candidates))
        overall_scores = {item["paper_id"]: item["score"] for item in overall["items"]}
        for row in candidates:
            pid = row["paper_id"]
            comparison = comparisons[pid]
            scores.append({
                "query_id": query, "paper_id": pid,
                "background_rating": row["background_rating"], "method_rating": row["method_rating"],
                "overall_similarity": overall_scores.get(pid, 0.0),
                "overall_eligible": int(pid in overall_scores),
                "s": comparison["target_similarity"], "d": comparison["difference_similarity"],
                "identical_difference": int(comparison["identical_difference"]),
            })

    write_csv(ROOT / "facet_scores.csv", scores)
    write_json(ROOT / "facet_protocol.json", manifest)
    print(f"Cached {len(scores)} scored pairs from {len(QUERY_IDS)} queries.")


def select_percentiles(values, percentiles):
    cuts = quantiles(values, n=100, method="inclusive")
    return [cuts[p - 1] for p in percentiles]


def calibrate(project, data):
    """Freeze proxy cutoffs using disjoint development scores without ratings."""
    use_project(project)
    from backend.facet_search import facet_comparisons

    # Exclude all test papers, including candidates dropped for missing facets.
    test_ids = set(json.loads((ROOT / "facet_representations.json").read_text(encoding="utf-8")))
    annotations = json.loads((data / INPUTS[0]).read_text(encoding="utf-8"))
    dev_pools = {
        str(qid): sorted(set(map(str, record["cands"])) - test_ids - {str(qid)})
        for qid, record in sorted(annotations.items())
        if str(qid) not in test_ids
    }
    dev_ids = set(dev_pools).union(*dev_pools.values())
    representations = read_representations(data / INPUTS[2], dev_ids)
    comparisons = {}
    for query, candidates in dev_pools.items():
        papers, facets = adapt_pool([query, *candidates], representations)
        rows = facet_comparisons(papers, facets, mode="other_methods", seed_id=query)
        if len(rows) > 1:
            comparisons[query] = rows

    s_percentiles = {
        query: select_percentiles([r["target_similarity"] for r in rows], TARGET_PERCENTILES)
        for query, rows in comparisons.items()
    }
    s_values = [round(median(values), 3) for values in zip(*s_percentiles.values(), strict=True)]
    d_scores = [
        r["difference_similarity"] for rows in comparisons.values() for r in rows
        if r["target_similarity"] >= s_values[1] and not r["identical_difference"]
    ]
    d_values = [round(value, 3) for value in select_percentiles(d_scores, METHOD_PERCENTILES)]
    sweeps = {"s_min": s_values, "d_max": d_values, "alpha": GUIDE_SWEEPS["alpha"]}
    default = {"s_min": s_values[1], "d_max": d_values[1], "alpha": PRODUCT_DEFAULT[2]}
    calibration = {
        "default": default,
        "sweeps": sweeps,
        "selection": {
            "s_min": "Median across development queries of within-query background score percentiles.",
            "d_max": "Pooled development method score percentiles after the central s cutoff and identical-method exclusion.",
            "labels_used": False,
            "decimal_places": 3,
            "s_percentiles": TARGET_PERCENTILES,
            "d_percentiles": METHOD_PERCENTILES,
        },
        "eval_papers_excluded": len(test_ids),
        "development_queries": [
            {"query_id": query, "scored_count": len(rows), "s_cutoffs": s_percentiles[query]}
            for query, rows in comparisons.items()
        ],
        "unusable_development_queries": sorted(dev_pools.keys() - comparisons.keys()),
        "development_method_scores": len(d_scores),
    }
    write_json(ROOT / "facet_calibration.json", calibration)
    print(f"Thresholds fixed on {len(comparisons)} development queries: {default}")


def read_scores():
    pools = defaultdict(list)
    with (ROOT / "facet_scores.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            for name in ("background_rating", "method_rating", "overall_eligible", "identical_difference"):
                row[name] = int(row[name])
            for name in ("overall_similarity", "s", "d"):
                row[name] = float(row[name])
            pools[row["query_id"]].append(row)
    if set(pools) != set(QUERY_IDS) or tuple(len(pools[q]) for q in QUERY_IDS) != EXPECTED_POOL:
        raise ValueError("The score cache does not contain the declared pool.")
    return pools


def rank(pool, configuration, params):
    if configuration == "overall":
        eligible = [r for r in pool if r["overall_eligible"]]
        score = lambda r: r["overall_similarity"]
    elif configuration == "A":
        eligible = [r for r in pool if r["s"] is not None]
        score = lambda r: r["s"]
    else:
        s_min, d_max, alpha = params
        eligible = [r for r in pool if r["s"] is not None and r["s"] >= s_min
                    and r["d"] < d_max and not r["identical_difference"]]
        difference_weight = round(1 - alpha, 8)
        score = lambda r: round(alpha * r["s"] + difference_weight * (1 - r["d"]), 6)
    return sorted(eligible, key=lambda r: (-score(r), r["paper_id"]))[:TOP_K]


def evaluate(pools, cases):
    rows = []
    for setting, configuration, params in cases:
        for query in QUERY_IDS:
            pool = pools[query]
            selected = rank(pool, configuration, params)
            for label, method_max in (("main", 1), ("strict", 0)):
                hits = sum(is_positive(row, method_max) for row in selected)
                positives = sum(is_positive(row, method_max) for row in pool)
                rows.append({
                    **setting, "label_definition": label, "query_id": query,
                    "pool_size": len(pool), "positives_in_pool": positives, "hits_at_5": hits,
                    "p_at_5": hits / TOP_K, "recall_at_5": hits / positives if positives else 0.0,
                    "returned_count": len(selected), "empty_result": int(not selected),
                    "returned_ids": " ".join(row["paper_id"] for row in selected),
                })
    return rows


def summarize(rows, keys):
    grouped = defaultdict(list)
    for row in rows:
        grouped[tuple(row[key] for key in keys)].append(row)
    return [
        {**dict(zip(keys, values, strict=True)), "queries": len(group),
         "macro_p_at_5": mean(r["p_at_5"] for r in group),
         "macro_recall_at_5": mean(r["recall_at_5"] for r in group),
         "avg_returned_count": mean(r["returned_count"] for r in group),
         "empty_result_rate": mean(r["empty_result"] for r in group)}
        for values, group in grouped.items()
    ]


def write_report(pools, default, sweeps, directory):
    ablation_cases = [
        ({"configuration": method}, method, (*default[:2], 1.0) if method == "B" else default)
        for method in ("overall", "A", "B", "C")
    ]
    sensitivity_cases = []
    for index, (parameter, values) in enumerate(sweeps.items()):
        for value in values:
            params = list(default)
            params[index] = value
            sensitivity_cases.append((
                {"parameter": parameter, "value": value, **dict(zip(sweeps, params, strict=True))}, "C", params
            ))

    ablation = evaluate(pools, ablation_cases)
    sensitivity = evaluate(pools, sensitivity_cases)
    a_summary = summarize(ablation, ("configuration", "label_definition"))
    s_summary = summarize(sensitivity, ("parameter", "value", "label_definition"))
    directory.mkdir(parents=True, exist_ok=True)
    write_csv(directory / "facet_ablation.csv", ablation)
    write_csv(directory / "facet_sensitivity.csv", sensitivity)
    write_csv(directory / "facet_ablation_summary.csv", a_summary)
    write_csv(directory / "facet_sensitivity_summary.csv", s_summary)


def report():
    pools = read_scores()
    calibration = json.loads((ROOT / "facet_calibration.json").read_text(encoding="utf-8"))
    sweeps = calibration["sweeps"]
    default = tuple(calibration["default"][key] for key in sweeps)
    write_report(pools, PRODUCT_DEFAULT, GUIDE_SWEEPS, ROOT / "original_thresholds")
    write_report(pools, default, sweeps, ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="stage", required=True)
    for stage, description in (
        ("score", "Build the shared evaluation pool and score cache."),
        ("calibrate", "Set thresholds on disjoint development queries without ratings."),
    ):
        command = subparsers.add_parser(stage, help=description)
        command.add_argument("--project", type=Path, default=ROOT.parents[2] / "Data-Mining-baseline")
        command.add_argument("--data", type=Path, default=ROOT / "CSFCube")
    subparsers.add_parser("report", help="Produce both sets of metrics from the frozen score cache.")
    args = parser.parse_args()
    if args.stage == "score":
        prepare(args.project.resolve(), args.data.resolve())
    elif args.stage == "calibrate":
        calibrate(args.project.resolve(), args.data.resolve())
    else:
        report()


if __name__ == "__main__":
    main()
