"""Search the three webpage recommendation parameters over the cached CSFCube scores."""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from itertools import product
from statistics import mean
from typing import NamedTuple

from .run_facets import GUIDE_SWEEPS, PRODUCT_DEFAULT, QUERY_IDS, ROOT, TOP_K, is_positive, rank, write_csv, write_json, write_report
from .run_web_facets import PROJECT, inputs, load_cache
from experiments.provenance import source_record


WEB_RESULTS = ROOT / "web_short_labels"
OUTPUT = WEB_RESULTS / "parameter_tuning"
RESULTS = PROJECT / "outputs" / "facet_evaluation"
REFERENCE = (0.10, 0.80, 0.70)
SELECTED = (0.10, 0.35, 0.70)
RANKING_SELECTED = (0.10, 0.35, 0.30)
GRID = {
    "s_min": tuple(i / 1000 for i in range(25, 501, 25)),
    "d_max": tuple(i / 100 for i in range(5, 101, 5)),
    "alpha": tuple(i / 100 for i in range(0, 101, 5)),
}
TUNED_SWEEPS = {
    "s_min": (0.05, 0.10, 0.15, 0.20, 0.40),
    "d_max": (0.15, 0.25, 0.35, 0.50, 0.80),
    "alpha": GUIDE_SWEEPS["alpha"],
}


class QueryResult(NamedTuple):
    hits: int
    strict_hits: int
    returned: int
    recall: float


def read_pools():
    pools = defaultdict(list)
    with (WEB_RESULTS / "facet_scores.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            for name in ("background_rating", "method_rating", "overall_eligible", "identical_difference"):
                row[name] = int(row[name])
            for name in ("s", "d", "overall_similarity"):
                row[name] = float(row[name]) if row[name] else None
            pools[row["query_id"]].append(row)
    if tuple(pools) != QUERY_IDS:
        raise ValueError("Expected the fixed five CSFCube evaluation queries.")
    return pools


def summarize(results):
    return {
        "macro_p_at_5": round(mean(r.hits for r in results) / TOP_K, 8),
        "strict_macro_p_at_5": round(mean(r.strict_hits for r in results) / TOP_K, 8),
        "macro_recall_at_5": mean(r.recall for r in results),
        "avg_returned_count": mean(r.returned for r in results),
        "empty_result_rate": mean(r.returned == 0 for r in results),
    }


def parameter_row(params):
    return dict(zip(GRID, params, strict=True))


def tune():
    pools = read_pools()
    positives = {q: sum(is_positive(r, 1) for r in rows) for q, rows in pools.items()}

    def measure(configuration, params, query):
        items = rank(pools[query], configuration, params)
        hits = sum(is_positive(r, 1) for r in items)
        return QueryResult(hits, sum(is_positive(r, 0) for r in items), len(items),
                           hits / positives[query] if positives[query] else 0.0)

    scores = {p: tuple(measure("C", p, q) for q in QUERY_IDS) for p in product(*GRID.values())}
    families = {
        "s_only": [p for p in scores if p[1:] == PRODUCT_DEFAULT[1:]],
        "s_only_with_regression_safe_d": [p for p in scores if p[1:] == SELECTED[1:]],
        "s_and_alpha": [p for p in scores if p[1] == PRODUCT_DEFAULT[1]],
        "joint": list(scores),
    }

    def select(candidates, indices):
        def objective(params):
            dev = [scores[params][i] for i in indices]
            distance = round(sum(abs(a - b) for a, b in zip(params, REFERENCE, strict=True)), 6)
            return (sum(r.hits for r in dev), sum(r.strict_hits for r in dev), sum(r.returned for r in dev), -distance)
        return max(candidates, key=objective)

    OUTPUT.mkdir(exist_ok=True)
    write_csv(OUTPUT / "grid.csv", [
        {**parameter_row(p), **summarize(results)} for p, results in scores.items()
    ])
    summary = []
    for name, params in (("webpage_default", PRODUCT_DEFAULT), ("lower_s_reference", REFERENCE),
                         ("selected_for_webpage", SELECTED)):
        summary.append({"experiment": name, "scope": "fixed",
                        **parameter_row(params), **summarize(scores[params])})
    for name in ("overall", "A"):
        summary.append({"experiment": name, "scope": "fixed",
                        **dict.fromkeys(GRID, ""), **summarize([measure(name, PRODUCT_DEFAULT, q) for q in QUERY_IDS])})

    folds = []
    for name, candidates in families.items():
        selected = select(candidates, tuple(range(len(QUERY_IDS))))
        summary.append({"experiment": name, "scope": "all_five_selected_and_measured",
                        **parameter_row(selected), **summarize(scores[selected])})
        held_out = []
        for i, query in enumerate(QUERY_IDS):
            train = tuple(index for index in range(len(QUERY_IDS)) if index != i)
            chosen = select(candidates, train)
            test_result = scores[chosen][i]
            held_out.append(test_result)
            folds.append({
                "experiment": name, "holdout_query": query, **parameter_row(chosen),
                "training_p_at_5": sum(scores[chosen][j].hits for j in train) / (len(train) * TOP_K),
                **summarize([test_result]),
            })
        summary.append({"experiment": name, "scope": "leave_one_query_out",
                        **dict.fromkeys(GRID, ""), **summarize(held_out)})

    write_csv(OUTPUT / "summary.csv", summary)
    write_csv(OUTPUT / "holdout.csv", folds)
    protocol = json.loads((WEB_RESULTS / "facet_protocol.json").read_text(encoding="utf-8"))
    write_json(OUTPUT / "protocol.json", {
        "project": protocol["project"],
        "dataset": protocol["dataset"],
        "extraction": protocol["extraction"],
        "pool_size": sum(map(len, pools.values())),
        "queries": QUERY_IDS,
        "grid": GRID,
        "combinations": len(scores),
        "family_sizes": {name: len(v) for name, v in families.items()},
        "tie_reference": dict(zip(GUIDE_SWEEPS, REFERENCE, strict=True)),
        "selected_for_webpage": parameter_row(SELECTED),
        "deployment_constraint": "Preserve the production generic-overlap regression rejection. "
                                 "Use the highest tested method-similarity cap satisfying it for the selected s and alpha.",
        "objective": "Training hits@5, strict hits@5, returned count, then proximity to the lower-s reference.",
    })
    print(f"Evaluated {len(scores)} combinations for {len(pools)} queries.")


def report_selected():
    sys.path.insert(0, str(PROJECT))
    from backend.facet_search import MODE_THRESHOLDS, recommend_facets

    if MODE_THRESHOLDS["other_methods"] != RANKING_SELECTED[:2]:
        raise ValueError("The local webpage thresholds differ from the selected config.")
    pools = read_pools()
    _, papers = inputs()
    facets = load_cache(papers)
    for query, rows in pools.items():
        cohort = [papers[query], *(papers[row["paper_id"]] for row in rows)]
        for configuration, reward in (("B", False), ("C", True)):
            live = recommend_facets(cohort, facets, mode="other_methods", seed_id=query,
                                    limit=TOP_K, use_difference=reward)
            params = RANKING_SELECTED if reward else (*RANKING_SELECTED[:2], 1.0)
            expected = rank(rows, configuration, params)
            if [r["paper_id"] for r in live["items"]] != [r["paper_id"] for r in expected]:
                raise ValueError(f"{configuration} differs from the local webpage on {query}.")
    ranking_sweeps = {**TUNED_SWEEPS, "alpha": (0.30, *TUNED_SWEEPS["alpha"])}
    write_report(pools, RANKING_SELECTED, ranking_sweeps, RESULTS)
    source = json.loads((WEB_RESULTS / "facet_protocol.json").read_text(encoding="utf-8"))
    provenance = source_record(PROJECT, [
        "backend/facet_search.py", "algorithms/embeddings.py",
        "backend/extract_facets.py", "experiments/facet_evaluation/run_facets.py",
        "experiments/facet_evaluation/run_web_facets.py",
        "experiments/facet_evaluation/tune_web_facets.py", "experiments/provenance.py",
    ])
    write_json(RESULTS / "facet_protocol.json", {
        **{key: source[key] for key in ("project", "dataset", "extraction", "queries", "relevance", "retained_pairs")},
        "recommender": {"base_commit": provenance["git_head"],
                        "changed_files": provenance["git_changes"],
                        "source_type": provenance["source_type"],
                        "source_hashes": provenance["source_hashes"]},
        "default": parameter_row(RANKING_SELECTED),
        "sweeps": ranking_sweeps,
        "score_cache": os.path.relpath(WEB_RESULTS / "facet_scores.csv", RESULTS),
        "webpage_b_and_c_verified": True,
    })
    print(f"Facet evaluation saved to {RESULTS}. B and C match the recommendation backend on all five queries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-selected", action="store_true")
    if parser.parse_args().report_selected:
        report_selected()
    else:
        tune()
