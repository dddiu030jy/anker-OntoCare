#!/usr/bin/env python3
"""Compare arms on dev and, once, on the holdout. Only the holdout numbers decide what ships."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sandbox  # noqa: E402

HOME = Path(__file__).parent
METRICS = ('score', 'mrr', 'mrr_zh', 'mrr_en', 'recall_1', 'recall_3', 'false_positive_rate', 'avg_ms')


def public(result):
    return {k: result.get(k) for k in METRICS}


def main():
    rows = []
    seed = sandbox.score(HOME / 'seed/retriever.py', 'holdout')
    baseline_dev = sandbox.score(HOME / 'seed/retriever.py', 'dev')
    for run in sorted((HOME / 'runs').iterdir()):
        state_file = run / 'lineage.json'
        if not state_file.exists():
            continue
        state = json.loads(state_file.read_text(encoding='utf-8'))
        best = max(state['archive'], key=lambda v: v['dev']['score'])
        holdout = sandbox.score(run / best['id'] / 'retriever.py', 'holdout')
        log = state['log']
        task = [e for e in log if e['kind'] == 'task']
        admitted = [e for e in task if e['outcome'] == 'admitted']
        depth, node = 0, best
        by_id = {v['id']: v for v in state['archive']}
        while node['parent']:
            depth += 1
            node = by_id[node['parent']]
        lineage, node = [best['id']], best
        while node['parent']:
            node = by_id[node['parent']]
            lineage.append(node['id'])
        improvers = {}
        for entry in task:
            bucket = improvers.setdefault(entry['improver'], {'proposals': 0, 'admitted': 0, 'gain': 0.0})
            bucket['proposals'] += 1
            bucket['admitted'] += entry['outcome'] == 'admitted'
            bucket['gain'] += max(entry.get('gain') or 0, 0)
        rows.append({'run': run.name, 'best': best['id'], 'dev': best['dev']['score'], 'holdout': public(holdout), 'archive': len(state['archive']),
                     'proposals': len(task), 'admitted': len(admitted), 'meta': sum(e['kind'] == 'meta' for e in log), 'lineage': lineage[::-1],
                     'worse_ancestors': sum(1 for i in lineage[:-1] if by_id[i]['dev']['score'] < by_id[by_id[i]['parent']]['dev']['score']),
                     'rejections': [e['outcome'][:60] for e in log if e['outcome'].startswith('reject')], 'improvers': improvers, 'cost_usd': state['cost_usd']})
    report = {'seed': {'dev': public(baseline_dev), 'holdout': public(seed)}, 'runs': rows}
    (HOME / 'runs/report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(report['seed'], ensure_ascii=False))
    for row in rows:
        h = row['holdout']
        print(f"{row['run']:14} best={row['best']} dev={row['dev']:.3f} holdout={h['score']} mrr={h['mrr']} zh={h['mrr_zh']} en={h['mrr_en']} r3={h['recall_3']} fpr={h['false_positive_rate']} ms={h['avg_ms']} archive={row['archive']} adm={row['admitted']}/{row['proposals']} meta={row['meta']} worse_anc={row['worse_ancestors']} ${row['cost_usd']}")


if __name__ == '__main__':
    main()
