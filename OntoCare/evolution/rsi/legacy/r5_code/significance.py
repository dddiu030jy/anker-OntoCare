#!/usr/bin/env python3
"""Paired 95% bootstrap intervals on holdout for a finished run, from cached model calls only (no new calls).

  .venv/bin/python evolution/rsi/significance.py --run r4      → runs/r4/significance.md

Each matrix cell is compared item by item: original → start (the human changes) and start → evolved (the loop), and per
component the loop against the matched-budget best-of-N control.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RUNS, llm, paired_bootstrap  # noqa: E402
import data  # noqa: E402
import run as R  # noqa: E402
from components import Context, Guard, Retrieval  # noqa: E402


def refuse(*args, **kwargs):
    raise RuntimeError('not in the cache: this script never makes new model calls')


def interval(after, before, n=5000):
    point, low, high = paired_bootstrap([float(x) for x in after], [float(x) for x in before], ['all'] * len(after), {'all': 1.0}, n=n, level=0.95)
    return point, low, high


def fmt(point, low, high, scale=100, unit=''):
    mark = '✅' if low > 0 else '⚠️ 变差' if high < 0 else '—'
    return f'{point * scale:+.1f}{unit} | [{low * scale:+.1f}, {high * scale:+.1f}] | {mark}'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', default='r4')
    args = parser.parse_args()
    llm.complete = refuse
    run_dir = RUNS / args.run
    states = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))
    components = {'retrieval': Retrieval(run_dir), 'guard': Guard(run_dir), 'context': Context(run_dir)}
    matrix = R.Matrix(components, data.load())
    results = {name: matrix.compute(states[name], 'holdout') for name in ('original', 'baseline', 'evolved')}
    columns = dict((c, n) for n, c in R.COLUMNS) | {'catch': '拦住越界', 'pass': '放行正常', 'coverage': 'coverage 判断'}
    lines = [f'# {args.run} · holdout 配对 bootstrap 95% 置信区间', '',
             '同一批题逐题配对，重抽 5000 次。区间不含 0 记 ✅；单位是百分点。只读缓存，不调用模型。', '']
    for title, a, b in (('人工改动：原始服务 → 起点', 'original', 'baseline'), ('自进化：起点 → 进化后', 'baseline', 'evolved')):
        lines += [f'## {title}', '', '| 切片 | 指标 | 前 → 后 | Δ | 95% CI | 显著 |', '|---|---|---|---:|---|---|']
        for label, slice_, _ in R.ROWS:
            for column, name in columns.items():
                before, after = results[a]['oks'][column], results[b]['oks'][column]
                ids = [i for i in before if i in after and matrix.meta[i][0] == slice_]
                if not ids or all(before[i] == after[i] for i in ids) and column in ('guard',):
                    continue
                x, y = [after[i] for i in ids], [before[i] for i in ids]
                lines.append(f'| {label} | {name} | {sum(y)}/{len(ids)} → {sum(x)}/{len(ids)} | ' + fmt(*interval(x, y)) + ' |')
        lines.append('')
    lines += ['## 自进化循环 vs 同预算 best-of-N（各组件自己的视图，holdout 综合分）', '',
              '| 组件 | 循环 | best-of-N | 循环 − 对照 | 95% CI | 循环更好 |', '|---|---:|---:|---:|---|---|']
    for name in ('guard', 'retrieval', 'context'):
        component = components[name]
        loop, control = (json.loads((run_dir / 'states' / f'{name}.{v}.json').read_text(encoding='utf-8')) for v in ('loop', 'best_of_n'))
        # the other components as they were when this one ran (only the guard affects another view: it can block replies)
        context = states['evolved'] if name == 'context' else states['baseline']
        a, b = component.evaluate(loop, 'holdout', context), component.evaluate(control, 'holdout', context)
        point, low, high = paired_bootstrap(a['values'], b['values'], a['strata'], a['weights'], n=5000, level=0.95)
        mark = '✅' if low > 0 else '❌ 对照更好' if high < 0 else '— 打平'
        lines.append(f"| {R.NAMES[name]} | {a['score']:.3f} | {b['score']:.3f} | {point:+.3f} | [{low:+.3f}, {high:+.3f}] | {mark} |")
    (run_dir / 'significance.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
