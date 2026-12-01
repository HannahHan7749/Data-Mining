from pathlib import Path
import argparse
import csv
import hashlib
import itertools
import json
import statistics
import subprocess
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO))
from algorithms.embeddings import Encoder, cosine
from algorithms.ranking import recommend_coverage
from backend.repository import get_papers
from backend.domains import DOMAINS, topic_tree
from backend.topic_scope import scoped_papers, child_groups

STRATEGIES = {
    'relevance_only': {'strategy': 'relevance'},
    'no_branch': {'strategy': 'diverse', 'branch_weight': 0},
    'full': {'strategy': 'diverse'},
}


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out, snapshot=None):
    if out.exists():
        raise ValueError('Output directory already exists; choose a new one to preserve frozen results')
    out.mkdir(parents=True)
    manifest = {'created_at': datetime.now(timezone.utc).isoformat(),
                'primary_case': 'reinforcement_learning',
                'cases_chosen_before_run': ['reinforcement_learning', 'data_mining'],
                'query_rule': 'server default query at domain root, no user query',
                'budget': 10, 'strategies': STRATEGIES,
                'metrics': 'CSO direct-child coverage, mean query cosine and mean pairwise cosine',
                'source_hashes': {}, 'cases': {}}
    for rel in ['algorithms/ranking.py', 'algorithms/embeddings.py', 'backend/domains.py',
                'backend/repository.py', 'backend/topic_scope.py', 'data/CSO.3.5.csv.zip']:
        manifest['source_hashes'][rel] = digest(REPO / rel)
    manifest['source_hashes']['run_guide_experiment.py'] = digest(Path(__file__))
    manifest['git_head'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    curves, summaries, selections = [], [], []
    for domain in manifest['cases_chosen_before_run']:
        raw_path = REPO / f'data/open_project/{domain}.json'
        before_hash = digest(raw_path)
        frozen_case = json.loads((snapshot / f'{domain}-snapshot.json').read_text(encoding='utf-8')) if snapshot else None
        papers = frozen_case['papers'] if frozen_case else json.loads(json.dumps(get_papers(domain)))
        if digest(raw_path) != before_hash:
            raise ValueError('Paper snapshot changed while loading')
        tree = topic_tree(domain)
        if frozen_case:
            assert tree == frozen_case['tree'], 'Topic tree differs from frozen input'
        scoped, topic, scope = scoped_papers(papers, domain, tree['root'])
        assert topic['children'], 'Root must have direct branches'
        groups = child_groups(scoped, domain, topic['id'])
        pool = [p for p in scoped if p.get('has_abstract')]
        available = set(g for p in pool for g in groups[p['paper_id']])
        names = [n for n in DOMAINS[domain].get('aliases', []) if ' ' in n]
        query = frozen_case['query'] if frozen_case else (min(names, key=len) if names else DOMAINS[domain]['root'])
        if frozen_case:
            assert groups == frozen_case['groups'], 'Branch assignments differ from frozen input'
        texts = [p['title'] + ' ' + p['abstract'] for p in pool]
        encoder = Encoder(texts)
        vectors = dict(zip([p['paper_id'] for p in pool], encoder.encode_texts(texts)))
        qv = encoder.encode(query)
        by_id = {p['paper_id']: p for p in pool}
        write_json(out / f'{domain}-snapshot.json', {'papers': papers, 'tree': tree, 'groups': groups, 'query': query})
        manifest['cases'][domain] = {'input_mode': 'frozen' if frozen_case else 'current_library',
            'raw_snapshot_hash': None if frozen_case else before_hash,
            'normalized_snapshot_hash': digest(out / f'{domain}-snapshot.json'),
            'topic_id': topic['id'], 'query': query, 'papers': len(scoped),
            'abstracts': len(pool), 'total_direct_branches': len(topic['children']),
            'available_direct_branches': len(available)}
        print(domain, manifest['cases'][domain], flush=True)
        for strategy, options in STRATEGIES.items():
            result = recommend_coverage(scoped, query=query, limit=10,
                                        include_zero_relevance=True, groups_by_paper=groups, **options)
            ids = [item['paper_id'] for item in result['items']]
            assert len(ids) == len(set(ids)) and all(pid in by_id for pid in ids)
            covered = set()
            for k, item in enumerate(result['items'], 1):
                covered.update(groups[item['paper_id']])
                prefix = ids[:k]
                redundancy = [cosine(vectors[a], vectors[b]) for a, b in itertools.combinations(prefix, 2)]
                row = {'domain': domain, 'topic_id': topic['id'], 'query': query,
                    'strategy': strategy, 'k': k, 'actual_returned': len(ids),
                    'covered_branches': len(covered), 'available_branches': len(available),
                    'mean_pair_similarity': statistics.mean(redundancy) if redundancy else None,
                    'mean_query_similarity': statistics.mean(cosine(qv, vectors[pid]) for pid in prefix),
                    'top_ids': json.dumps(prefix, ensure_ascii=False)}
                curves.append(row)
                selections.append({'domain': domain, 'strategy': strategy, 'rank': k,
                    'paper_id': item['paper_id'], 'title': by_id[item['paper_id']]['title'],
                    'branch_ids': json.dumps(groups[item['paper_id']]),
                    'selection': json.dumps(item['selection'], ensure_ascii=False)})
            if ids:
                summaries.append(dict(curves[-1]))
            else:
                summaries.append({'domain': domain, 'topic_id': topic['id'], 'query': query,
                    'strategy': strategy, 'k': 0, 'actual_returned': 0, 'covered_branches': 0,
                    'available_branches': len(available), 'mean_pair_similarity': None,
                    'mean_query_similarity': None, 'top_ids': '[]'})
            print(strategy, {key: summaries[-1][key] for key in
                  ['actual_returned', 'covered_branches', 'mean_pair_similarity', 'mean_query_similarity']}, flush=True)
    write_csv(out / 'guide_curves.csv', curves)
    write_csv(out / 'guide_quality.csv', summaries)
    write_csv(out / 'guide_selections.csv', selections)
    write_json(out / 'manifest.json', manifest)
    plot(out, curves, summaries, manifest)


def plot(out, curves, summaries, manifest):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.font_manager import FontProperties
    font_path = Path(r'C:\Windows\Fonts\msyh.ttc')
    font = FontProperties(fname=str(font_path)) if font_path.exists() else FontProperties(family=['Noto Sans CJK SC', 'sans-serif'])
    plt.rcParams.update({'svg.fonttype': 'path', 'axes.unicode_minus': False})
    colors = {'relevance_only': '#829cbd', 'no_branch': '#baa7c9', 'full': '#409c87'}
    labels = {'relevance_only': '仅相关性', 'no_branch': '去掉分支奖励', 'full': '完整导览'}
    for domain in manifest['cases_chosen_before_run']:
        fig = plt.figure(figsize=(8, 8.4), dpi=200)
        grid = fig.add_gridspec(2, 2, height_ratios=[1.55, 1], hspace=.55, wspace=.44)
        ax = fig.add_subplot(grid[0, :])
        for strategy in STRATEGIES:
            rows = [r for r in curves if r['domain'] == domain and r['strategy'] == strategy]
            ax.plot([r['k'] for r in rows], [r['covered_branches'] for r in rows],
                    marker='o', markersize=4, linewidth=2, color=colors[strategy], label=labels[strategy])
            if rows:
                r = rows[-1]
                ax.annotate(str(r['covered_branches']), (r['k'], r['covered_branches']),
                            xytext=(7, 2 if strategy != 'no_branch' else -12), textcoords='offset points',
                            color=colors[strategy], fontsize=11)
        ax.set_xticks(range(1, 11))
        ax.set_xlim(.8, 10.65)
        ax.set_ylim(bottom=0)
        ax.set_xlabel('阅读清单长度 k', fontproperties=font, fontsize=12)
        ax.set_ylabel('累计覆盖直接分支数', fontproperties=font, fontsize=12)
        ax.legend(prop=font, frameon=False, loc='upper left')
        ax.set_title('相同阅读预算下的分支覆盖', fontproperties=font, fontsize=15, pad=14)
        for index, (metric, title) in enumerate([
                ('mean_pair_similarity', '论文间平均相似度 ↓'),
                ('mean_query_similarity', '平均主题相似度 ↑')]):
            sub = fig.add_subplot(grid[1, index])
            rows = [r for r in summaries if r['domain'] == domain]
            assert len({r['k'] for r in rows}) == 1, 'Quality bars require common list length'
            values = [r[metric] for r in rows]
            bars = sub.bar(range(3), values, color=[colors[r['strategy']] for r in rows], width=.57)
            sub.set_xticks(range(3), [labels[r['strategy']] for r in rows], fontproperties=font, fontsize=9)
            sub.set_ylim(0, max(values)*1.3 if max(values) else 1)
            sub.set_title(title, fontproperties=font, fontsize=12, pad=12)
            for bar, value in zip(bars, values):
                sub.text(bar.get_x()+bar.get_width()/2, value+max(values)*.04,
                         f'{value:.3f}', ha='center', fontsize=10, color='#29424b')
        for sub in fig.axes:
            sub.set_axisbelow(True)
            sub.yaxis.grid(True, color='#e7edef', linewidth=.7)
            sub.spines[['top', 'right']].set_visible(False)
            sub.spines[['left', 'bottom']].set_color('#ccd9dd')
            sub.tick_params(colors='#29424b')
        case = manifest['cases'][domain]
        label = DOMAINS[domain]['label']
        fig.suptitle(f'{label} · 导览覆盖与文本相关性', fontproperties=font, fontsize=18, y=.985, color='#29424b')
        fig.text(.5, .02, f"{case['abstracts']} 篇有摘要论文；{case['available_direct_branches']} 个可覆盖分支；下方为 k=10。\n"
                 '主题相关性与论文间相似度均使用 TF-IDF 余弦相似度。', ha='center',
                 fontproperties=font, fontsize=10, color='#526b80', linespacing=1.6)
        fig.subplots_adjust(left=.115, right=.97, top=.89, bottom=.14)
        name = '07-reading-guide' if domain == 'reinforcement_learning' else '07-reading-guide-data-mining'
        fig.savefig(out / f'{name}.svg', bbox_inches='tight', pad_inches=.04)
        fig.savefig(out / f'{name}.png', bbox_inches='tight', pad_inches=.04)
        plt.close(fig)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--snapshot', type=Path, help='Directory containing frozen domain snapshots')
    args = parser.parse_args()
    run(args.output.resolve(), args.snapshot.resolve() if args.snapshot else None)
