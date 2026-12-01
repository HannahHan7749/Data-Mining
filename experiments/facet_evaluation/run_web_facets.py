"""Build the CSFCube evaluation cache with the project's model-generated facet labels."""
import argparse
import csv
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import chain
from pathlib import Path
from statistics import mean
from time import sleep
from urllib.error import HTTPError, URLError

from .run_facets import (
    GUIDE_SWEEPS, PRODUCT_DEFAULT, PROJECT_COMMIT, QUERY_IDS, ROOT, TOP_K,
    evaluate, is_positive, rank, use_project, write_csv, write_json, write_report,
)


OUTPUT = ROOT / "web_short_labels"
CACHE = OUTPUT / "facets.jsonl"
PROJECT = ROOT.parents[1]
BASE_PROJECT = PROJECT.parent / "Data-Mining-baseline"
MODEL = "deepseek-flash"
SELECTION_SWEEPS = {
    "s_min": (0.1, 0.2, *GUIDE_SWEEPS["s_min"]),
    "d_max": (0.4, 0.6, *GUIDE_SWEEPS["d_max"]),
    "alpha": GUIDE_SWEEPS["alpha"],
}


def inputs():
    with (ROOT / "facet_pool.csv").open(encoding="utf-8", newline="") as stream:
        pairs = [row for row in csv.DictReader(stream) if row["included"] == "1"]
    representations = json.loads((ROOT / "facet_representations.json").read_text(encoding="utf-8"))
    ids = {row["paper_id"] for row in pairs}
    expected = tuple(dict.fromkeys((*QUERY_IDS, *sorted(ids))))
    if len(pairs) != 466 or len(expected) != 455:
        raise ValueError("The original shared object pool must contain 466 pairs and 455 unique papers.")
    papers = {pid: {"paper_id": pid, "title": representations[pid]["title"],
                    "abstract": representations[pid]["abstract"], "has_abstract": True} for pid in expected}
    return pairs, papers


def load_cache(papers):
    if not CACHE.exists():
        return {}
    with CACHE.open(encoding="utf-8") as stream:
        records = [json.loads(line) for line in stream]
    facets = {r["paper_id"]: r for r in records}
    if len(facets) != len(records) or not facets.keys() <= papers.keys() or any(
        r["source"] != f"api:{MODEL}" or r["project_commit"] != PROJECT_COMMIT for r in records
    ):
        raise ValueError("The extraction cache does not match the declared model, source or paper set.")
    return facets


def extract_one(paper, extract):
    for attempt in range(3):
        try:
            return extract(paper, "api", MODEL)
        except HTTPError as error:
            if error.code not in {408, 429} and not 500 <= error.code < 600:
                raise RuntimeError(f"DeepSeek API returned HTTP {error.code}.") from None
            if attempt == 2:
                raise RuntimeError(f"DeepSeek API remained unavailable (HTTP {error.code}).") from None
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            if attempt == 2:
                raise RuntimeError(f"DeepSeek extraction failed ({type(error).__name__}).") from None
        except ValueError as error:
            if attempt == 2 or not str(error).startswith("模型返回空内容"):
                raise
        sleep(3 * (2 ** attempt))


def extract_batch(limit, workers):
    use_project(BASE_PROJECT)
    from backend.extract_facets import model_extract
    from backend.file_lock import exclusive_lock

    if not os.getenv("MODEL_API_KEY"):
        raise ValueError("MODEL_API_KEY is missing from the process environment.")
    _, papers = inputs()
    OUTPUT.mkdir(exist_ok=True)
    with exclusive_lock(CACHE.with_suffix(".lock")):
        cached = load_cache(papers)
        pending = [paper for pid, paper in papers.items() if pid not in cached][:limit]
        total = len(cached)
        print(f"{total}/{len(papers)} cached. This run: {len(pending)} requests.", flush=True)
        with CACHE.open("a", encoding="utf-8", buffering=1) as stream, ThreadPoolExecutor(
                max_workers=workers) as pool:
            tasks = {pool.submit(extract_one, paper, model_extract): paper["paper_id"] for paper in pending}
            try:
                for task in as_completed(tasks):
                    record = task.result()
                    record["project_commit"] = PROJECT_COMMIT
                    stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                    total += 1
                    if total % 25 == 0 or total == len(cached) + len(pending):
                        print(f"{total}/{len(papers)} extracted.", flush=True)
            except Exception:
                for task in tasks:
                    task.cancel()
                raise


def cross_validate(pools):
    candidates = [PRODUCT_DEFAULT]
    for index, values in enumerate(SELECTION_SWEEPS.values()):
        for value in values:
            if value != PRODUCT_DEFAULT[index]:
                candidates.append((*PRODUCT_DEFAULT[:index], value, *PRODUCT_DEFAULT[index + 1:]))
    settings = [
        (dict(zip(GUIDE_SWEEPS, params, strict=True)), "C", params)
        for params in candidates
    ]
    results = evaluate(pools, settings)
    write_csv(OUTPUT / "parameter_selection_grid.csv", results)
    metrics = {
        (tuple(row[key] for key in GUIDE_SWEEPS), row["query_id"]): row
        for row in results if row["label_definition"] == "main"
    }
    folds = []
    for holdout in QUERY_IDS:
        development = [query for query in QUERY_IDS if query != holdout]

        def objective(params):
            dev_rows = [metrics[params, query] for query in development]
            return (sum(r["hits_at_5"] for r in dev_rows), params == PRODUCT_DEFAULT,
                    sum(r["returned_count"] for r in dev_rows),
                    -sum(abs(a - b) for a, b in zip(params, PRODUCT_DEFAULT, strict=True)))

        selected = max(candidates, key=objective)
        held_out = metrics[selected, holdout]
        default = metrics[PRODUCT_DEFAULT, holdout]
        folds.append({
            "holdout_query": holdout,
            **dict(zip(GUIDE_SWEEPS, selected, strict=True)),
            "development_p_at_5": mean(metrics[selected, query]["p_at_5"] for query in development),
            "holdout_p_at_5": held_out["p_at_5"],
            "holdout_recall_at_5": held_out["recall_at_5"],
            "holdout_returned_count": held_out["returned_count"],
            "default_p_at_5": default["p_at_5"],
            "default_returned_count": default["returned_count"],
        })
    write_csv(OUTPUT / "parameter_selection_holdout.csv", folds)
    return {
        "selection_sweeps": SELECTION_SWEEPS,
        "selection_rule": "Leave one query out. Maximize development hits at five; favor the product "
                          "default on ties, then more returns, then smaller parameter change.",
        "folds": len(folds),
        "holdout_macro_p_at_5": mean(row["holdout_p_at_5"] for row in folds),
        "holdout_avg_returned_count": mean(row["holdout_returned_count"] for row in folds),
        "default_macro_p_at_5": mean(row["default_p_at_5"] for row in folds),
        "default_avg_returned_count": mean(row["default_returned_count"] for row in folds),
    }


def score_and_evaluate():
    use_project(BASE_PROJECT)
    from backend.facet_search import (
        MAX_DIFFERENCE_SIMILARITY, MIN_TARGET_SIMILARITY, facet_comparisons, facet_text, recommend_facets,
    )

    if PRODUCT_DEFAULT[:2] != (MIN_TARGET_SIMILARITY, MAX_DIFFERENCE_SIMILARITY):
        raise ValueError("The experiment thresholds do not match the webpage code.")
    pairs, papers = inputs()
    facets = load_cache(papers)
    if len(facets) != len(papers):
        raise ValueError(f"Extraction incomplete: {len(facets)}/{len(papers)} papers cached.")
    usable = {
        pid for pid, record in facets.items()
        if facet_text(record, "problems") and facet_text(record, "methods")
    }
    pools = {}
    audit = []
    query_coverage = []
    for query in QUERY_IDS:
        raw = [
            {"query_id": query, "paper_id": row["paper_id"],
             "background_rating": int(row["background_rating"]), "method_rating": int(row["method_rating"])}
            for row in pairs if row["query_id"] == query
        ]
        audit.extend({
            **row, "candidate_has_required_facets": int(row["paper_id"] in usable),
            "query_has_required_facets": int(query in usable),
        } for row in raw)
        rows = [row for row in raw if row["paper_id"] in usable]
        cohort = [papers[query], *(papers[row["paper_id"]] for row in rows)]
        comparisons = {
            r["paper_id"]: r for r in facet_comparisons(cohort, facets, mode="other_methods", seed_id=query)
        }
        if query in usable and set(comparisons) != {r["paper_id"] for r in rows}:
            raise ValueError(f"The webpage comparator changed the eligible pool for {query}.")
        overall = recommend_facets(cohort, facets, mode="overall", seed_id=query, limit=len(rows))
        whole = {r["paper_id"]: r["score"] for r in overall["items"]}
        scored = []
        for row in rows:
            pid = row["paper_id"]
            comparison = comparisons.get(pid, {})
            scored.append({
                **row, "overall_similarity": whole.get(pid, 0.0), "overall_eligible": int(pid in whole),
                "s": comparison.get("target_similarity"), "d": comparison.get("difference_similarity"),
                "identical_difference": int(comparison.get("identical_difference", False)),
            })
        product_result = recommend_facets(cohort, facets, mode="other_methods", seed_id=query, limit=TOP_K)
        expected = [r["paper_id"] for r in product_result["items"]]
        actual = [r["paper_id"] for r in rank(scored, "C", PRODUCT_DEFAULT)]
        if expected != actual:
            raise ValueError(f"Figure 5 C does not reproduce the webpage order for {query}.")
        pools[query] = scored
        query_coverage.append({
            "query_id": query, "query_has_required_facets": int(query in usable),
            "input_pairs": len(raw), "retained_pairs": len(rows), "compared_pairs": len(comparisons),
            "input_main_positives": sum(is_positive(r, 1) for r in raw),
            "retained_main_positives": sum(is_positive(r, 1) for r in scored),
            "retained_strict_positives": sum(is_positive(r, 0) for r in scored),
        })
    scores = list(chain.from_iterable(pools.values()))
    if not scores:
        raise ValueError("Extraction produced no candidates with both required facets.")
    write_csv(OUTPUT / "facet_scores.csv", scores)
    write_csv(OUTPUT / "facet_pool.csv", audit)
    write_csv(OUTPUT / "facet_coverage.csv", query_coverage)
    write_report(pools, PRODUCT_DEFAULT, GUIDE_SWEEPS, OUTPUT)
    selection = cross_validate(pools)
    inputs_protocol = json.loads((ROOT / "facet_protocol.json").read_text(encoding="utf-8"))
    write_json(OUTPUT / "facet_protocol.json", {
        **inputs_protocol,
        "extraction": {"source": f"api:{MODEL}", "entry_point": "backend.extract_facets.model_extract",
                       "paper_count": len(facets), "usable_paper_count": len(usable)},
        "input_pairs": len(pairs),
        "retained_pairs": len(scores),
        "missing_facets": "Candidates without a problem or method label are omitted once for all "
                          "configurations. A query without either required label remains in the evaluation.",
        "undefined_recall": "Recall@5 is set to 0 if no adjudicated positive remains in the shared pool.",
        "webpage_default_verified": True,
        "parameter_selection": selection,
    })
    print(f"Verified webpage rankings for {len(pools)} queries; {len(scores)}/{len(pairs)} pairs in the common pool.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("extract", "evaluate"), nargs="?", default="extract")
    parser.add_argument("--limit", type=int, help="Maximum number of new extractions for this run.")
    parser.add_argument("--workers", type=int, default=10)
    args = parser.parse_args()
    if (args.limit is not None and args.limit < 1) or args.workers < 1:
        parser.error("--limit and --workers must be positive")
    if args.stage == "extract":
        extract_batch(args.limit, args.workers)
    else:
        score_and_evaluate()


if __name__ == "__main__":
    main()
