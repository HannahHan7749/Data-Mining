from pathlib import Path
import argparse
import csv
import hashlib
import json
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from algorithms.ranking import recommend_coverage
from backend.domains import DOMAINS, topic_tree
from backend.topic_scope import scoped_papers, child_groups

parser = argparse.ArgumentParser(description='Compare branch rewards across populated CSO topics')
parser.add_argument('--source', type=Path, default=HERE / 'results/guide-experiment-20261130')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
SOURCE = args.source.resolve()
OUT = args.output.resolve()
OUT.mkdir(parents=True, exist_ok=False)
manifest = json.loads((SOURCE / 'manifest.json').read_text(encoding='utf-8'))
for name, expected in manifest['source_hashes'].items():
    if name not in {'algorithms/ranking.py', 'algorithms/embeddings.py', 'backend/domains.py', 'backend/topic_scope.py', 'data/CSO.3.5.csv.zip'}:
        continue
    current = (REPO / name).read_bytes()
    frozen = (SOURCE / 'source' / name).read_bytes()
    if name.endswith('.py'):
        current = current.replace(b'\r\n', b'\n')
        frozen = frozen.replace(b'\r\n', b'\n')
    assert hashlib.sha256(current).digest() == hashlib.sha256(frozen).digest(), name

rows, selections, excluded = [], [], []
for domain in manifest['cases_chosen_before_run']:
    snapshot = json.loads((SOURCE / f'{domain}-snapshot.json').read_text(encoding='utf-8'))
    papers = snapshot['papers']
    tree = snapshot['tree']
    assert tree == topic_tree(domain), 'Topic tree changed'
    nodes = sorted([n for n in tree['nodes'] if n['children']], key=lambda n: n['id'])
    for i, node in enumerate(nodes):
        scoped, _, scope = scoped_papers(papers, domain, node['id'])
        pool = [p for p in scoped if p.get('has_abstract')]
        if len(pool) < 10:
            excluded.append({'domain': domain, 'topic': node['label'], 'reason': 'fewer than 10 abstracts', 'abstracts': len(pool)})
            continue
        groups = child_groups(scoped, domain, node['id'])
        available = set(g for p in pool for g in groups[p['paper_id']])
        if len(available) < 2:
            excluded.append({'domain': domain, 'topic': node['label'], 'reason': 'fewer than 2 available branches', 'abstracts': len(pool)})
            continue
        names = [name for name in DOMAINS[domain].get('aliases', []) if ' ' in name]
        query = (min(names, key=len) if names else DOMAINS[domain]['root']) if scope == 'domain' else node['label']
        results = {}
        for variant, weight in [('no_branch', 0), ('full', .15)]:
            result = recommend_coverage(scoped, query=query, limit=10, strategy='diverse',
                include_zero_relevance=True, groups_by_paper=groups, branch_weight=weight)
            ids = [p['paper_id'] for p in result['items']]
            covered = set()
            counts = []
            for pid in ids:
                covered.update(groups[pid])
                counts.append(len(covered))
            results[variant] = {'ids': ids, 'coverage': counts, 'returned': len(ids)}
        a, b = results['no_branch'], results['full']
        assert a['returned'] == b['returned'], 'Eligibility must be identical'
        if a['returned'] < 10:
            excluded.append({'domain': domain, 'topic': node['label'], 'reason': 'fewer than 10 eligible papers after relevance floor', 'abstracts': len(pool)})
            selections.append({'domain': domain, 'topic': node['label'], 'query': query, 'results': results, 'eligible_for_summary': False})
            continue
        row = {'domain': domain, 'topic': node['label'], 'topic_id': node['id'], 'query': query,
            'abstracts': len(pool), 'available_branches': len(available),
            'no_branch_at10': a['coverage'][-1], 'full_at10': b['coverage'][-1],
            'coverage_gain_at10': b['coverage'][-1] - a['coverage'][-1],
            'same_order': a['ids'] == b['ids'], 'same_set': set(a['ids']) == set(b['ids']),
            'prefix_gain_sum': sum(y-x for x, y in zip(a['coverage'], b['coverage']))}
        rows.append(row)
        selections.append({'domain': domain, 'topic': node['label'], 'query': query,
                           'results': results, 'groups': groups, 'eligible_for_summary': True})
        print(domain, node['label'], 'coverage', row['no_branch_at10'], '->', row['full_at10'], flush=True)
    print('Scanned', domain, len(nodes), 'nonleaf topics', flush=True)

for name, data in [('branch_reward_cases.csv', rows), ('excluded_cases.csv', excluded)]:
    if data:
        with (OUT / name).open('w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
(OUT / 'selections.json').write_text(json.dumps(selections, ensure_ascii=False, indent=2), encoding='utf-8')
summary = {'cases': len(rows), 'excluded': len(excluded),
    'coverage_improved': sum(r['coverage_gain_at10'] > 0 for r in rows),
    'coverage_unchanged': sum(r['coverage_gain_at10'] == 0 for r in rows),
    'coverage_worse': sum(r['coverage_gain_at10'] < 0 for r in rows),
    'same_order': sum(r['same_order'] for r in rows),
    'mean_gain_at10': sum(r['coverage_gain_at10'] for r in rows)/len(rows) if rows else None,
    'mean_coverage_no_branch': sum(r['no_branch_at10'] for r in rows)/len(rows) if rows else None,
    'mean_coverage_full': sum(r['full_at10'] for r in rows)/len(rows) if rows else None,
    'input': str(SOURCE), 'case_rule': 'all nonleaf topics in both frozen domains; >=10 abstracts, >=2 available direct branches, >=10 eligible under common floor',
    'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=False, indent=2))
