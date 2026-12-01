from pathlib import Path
import argparse
import hashlib
import itertools
import json
import statistics
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_guide_experiment as experiment
from algorithms.embeddings import Encoder, cosine
from algorithms.ranking import recommend_coverage
from backend.topic_scope import scoped_papers, child_groups

parser = argparse.ArgumentParser(description='Plot the clustering reading-guide case')
parser.add_argument('--source', type=Path, default=HERE / 'results/guide-experiment-20261130')
parser.add_argument('--audit', type=Path, default=HERE / 'results/branch-reward-audit-20261130')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
SOURCE = args.source.resolve()
AUDIT = args.audit.resolve()
OUT = args.output.resolve()
OUT.mkdir(parents=True, exist_ok=False)
domain = 'data_mining'
snapshot = json.loads((SOURCE / f'{domain}-snapshot.json').read_text(encoding='utf-8'))
node = next(n for n in snapshot['tree']['nodes'] if n['label'] == 'clustering')
papers, _, _ = scoped_papers(snapshot['papers'], domain, node['id'])
groups = child_groups(papers, domain, node['id'])
pool = [p for p in papers if p.get('has_abstract')]
texts = [p['title'] + ' ' + p['abstract'] for p in pool]
encoder = Encoder(texts)
vectors = dict(zip([p['paper_id'] for p in pool], encoder.encode_texts(texts)))
query = node['label']
qv = encoder.encode(query)
available = set(g for p in pool for g in groups[p['paper_id']])
audit_case = next(r for r in json.loads((AUDIT / 'selections.json').read_text(encoding='utf-8'))
                  if r['domain'] == domain and r['topic'] == 'clustering')
curves, quality, orders = [], [], {}
for strategy, options in experiment.STRATEGIES.items():
    result = recommend_coverage(papers, query=query, limit=10, include_zero_relevance=True,
                                groups_by_paper=groups, **options)
    ids = [item['paper_id'] for item in result['items']]
    assert len(ids) == 10
    if strategy != 'relevance_only':
        assert ids == audit_case['results'][strategy]['ids']
    orders[strategy] = result
    for k in range(1, 11):
        prefix = ids[:k]
        pairs = [cosine(vectors[a], vectors[b]) for a, b in itertools.combinations(prefix, 2)]
        curves.append({'domain': domain, 'topic_id': node['id'], 'query': query, 'strategy': strategy,
            'k': k, 'actual_returned': len(ids), 'covered_branches': len(set(g for pid in prefix for g in groups[pid])),
            'available_branches': len(available), 'mean_pair_similarity': statistics.mean(pairs) if pairs else None,
            'mean_query_similarity': statistics.mean(cosine(qv, vectors[pid]) for pid in prefix),
            'top_ids': json.dumps(prefix)})
    quality.append(dict(curves[-1]))
manifest = {'cases_chosen_before_run': [domain],
    'cases': {domain: {'abstracts': len(pool), 'available_direct_branches': len(available)}},
    'topic_id': node['id'], 'query': query,
    'selection_context': 'Illustrative clustering case selected after inspecting all 9 eligible topic cases; not a representative average.',
    'batch_summary': json.loads((AUDIT / 'summary.json').read_text(encoding='utf-8')),
    'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
experiment.write_csv(OUT / 'guide_curves.csv', curves)
experiment.write_csv(OUT / 'guide_quality.csv', quality)
experiment.write_json(OUT / 'selections.json', orders)
experiment.write_json(OUT / 'manifest.json', manifest)
experiment.DOMAINS[domain] = {**experiment.DOMAINS[domain], 'label': '聚类（clustering）案例'}
experiment.plot(OUT, curves, quality, manifest)
for suffix in ['svg', 'png']:
    (OUT / f'07-reading-guide-data-mining.{suffix}').replace(OUT / f'07-reading-guide-clustering.{suffix}')
for row in quality:
    print(row['strategy'], {k: row[k] for k in ['covered_branches', 'mean_pair_similarity', 'mean_query_similarity']})
