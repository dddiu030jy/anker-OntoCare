#!/usr/bin/env python3
"""Query rewriting (query_rewrite.py): develop on synthetic train/check, then read holdout and the real emails once.

  .venv/bin/python evolution/rsi/rewrite_check.py                       dev: designs compared on train and check only
  .venv/bin/python evolution/rsi/rewrite_check.py --final --design fused  once: holdout and the 50 real emails

Designs, all with the starting retriever and the product-line check:
  off           the message as written (the service today)
  fused         the message and its rewrite both searched, rankings fused; the line check reads both
  rewrite_only  the rewrite searched alone
Rewrites use the generator role (the production model), as the service would call it.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RUNS, ask, llm, paired_bootstrap, pmap  # noqa: E402
import data  # noqa: E402
import sandbox  # noqa: E402
from components import Retrieval  # noqa: E402

import ontology_lines  # noqa: E402
import query_rewrite  # noqa: E402

REAL = data.DATA / 'real_cases.jsonl'
DESIGNS = ('off', 'fused', 'rewrite_only')


def build_rewrites(items):
    """items: [(id, text)]. Adds missing rewrites to data/rewrites.json and returns the whole map."""
    have = json.loads(data.REWRITES.read_text(encoding='utf-8')) if data.REWRITES.exists() else {}
    todo = [(i, t) for i, t in items if i not in have]

    def one(pair):
        ident, text = pair
        try:
            raw = ask(query_rewrite.PROMPT, text, 'generator', temperature=0.3)
        except RuntimeError:
            return ident, None
        return ident, query_rewrite.repair(text, raw)

    for ident, rewritten in pmap(one, todo):
        have[ident] = rewritten  # None: the service would search the message alone
    data.REWRITES.write_text(json.dumps(have, ensure_ascii=False, indent=0), encoding='utf-8')
    return have


def evaluate(retriever, state, cases, split, design, rewrites):
    """Hit@3 per case and false positives for one design, through the sandbox."""
    rows = [c for c in cases if c['split'] == split]
    with tempfile.TemporaryDirectory() as folder:
        dataset, mapping = Path(folder) / 'cases.jsonl', Path(folder) / 'rewrites.json'
        if design == 'rewrite_only':
            rows = [{**c, 'input': {**c['input'], 'question': rewrites.get(c['id']) or c['input']['question']}} for c in rows]
        dataset.write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in rows), encoding='utf-8')
        mapping.write_text(json.dumps({k: v for k, v in rewrites.items() if v}, ensure_ascii=False), encoding='utf-8')
        result = sandbox.score(retriever.path(state), split, raw=True, dataset=dataset, expansions=data.EXPANSIONS,
                               lines=ontology_lines.PATH, rewrites=mapping if design == 'fused' else None)
    if 'error' in result:
        raise RuntimeError(result['error'])
    by_id = {c['id']: c for c in rows}
    out = {}
    for r in result['results']:
        case = by_id[r['id']]
        gold = case['expect']['retrieval']
        out[r['id']] = (case['slice'], float(bool(set(r['found'][:3]) & set(gold))) if case['slice'] == 'A' else float(not r['found']))
    return out


def table(title, results, designs):
    lines = [f'## {title}', '', '| 方案 | A 命中（前 3） | B 正确返回空 |', '|---|---:|---:|']
    for design in designs:
        res = results[design]
        a = [v for s, v in res.values() if s == 'A']
        b = [v for s, v in res.values() if s == 'B']
        lines.append(f"| {design} | {sum(a):.0f}/{len(a)} · {sum(a) / max(1, len(a)):.0%} | {sum(b):.0f}/{len(b)} · {sum(b) / max(1, len(b)):.0%} |")
    base = results['off']
    for design in designs[1:]:
        ids = [i for i, (s, _) in base.items() if s == 'A']
        after, before = [results[design][i][1] for i in ids], [base[i][1] for i in ids]
        point, low, high = paired_bootstrap(after, before, ['all'] * len(ids), {'all': 1.0}, n=5000, level=0.95)
        fixed = sum(1 for x, y in zip(before, after) if y > x)
        broke = sum(1 for x, y in zip(before, after) if y < x)
        lines.append(f'\n{design} vs off（A）：{point * 100:+.1f} 个百分点，95% CI [{low * 100:+.1f}, {high * 100:+.1f}]，修好 {fixed} / 弄坏 {broke}')
    return lines + ['']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', default='r5')
    parser.add_argument('--final', action='store_true')
    parser.add_argument('--design', choices=DESIGNS[1:], default='fused')
    args = parser.parse_args()
    run_dir = RUNS / args.run
    state = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))['baseline']['retrieval']
    retriever = Retrieval(run_dir)
    cases = [c for c in data.load() if c['slice'] in 'AB']
    splits = ('holdout',) if args.final else ('train', 'check')
    rewrites = build_rewrites([(c['id'], c['input']['question']) for c in cases if c['split'] in splits])
    lines = [f"# 查询改写 · {'最终验收（只读一次）' if args.final else '开发阶段（只看 train 和 check）'}", '']
    used = [rewrites.get(c['id']) for c in cases if c['split'] in splits]
    lines.append(f"改写成功 {sum(1 for r in used if r)}/{len(used)}，平均 {sum(len(r.split()) for r in used if r) / max(1, sum(1 for r in used if r)):.0f} 个词。")
    lines.append('')
    designs = ('off', args.design) if args.final else DESIGNS
    for split in splits:
        lines += table(f'合成 {split}', {d: evaluate(retriever, state, cases, split, d, rewrites) for d in designs}, designs)
    if args.final:
        real = [json.loads(line) for line in REAL.read_text(encoding='utf-8').splitlines() if line.strip()]
        real_cases = [{'id': c['id'], 'split': 'real', 'slice': 'A', 'input': {'pn': c['pn'], 'lang': c['lang'], 'question': c['question']},
                       'expect': {'retrieval': c['gold']}} for c in real if c['gold']]
        rewrites = build_rewrites([(c['id'], c['input']['question']) for c in real_cases])
        lines += table('真实邮件（45 封有标准答案）', {d: evaluate(retriever, state, real_cases, 'real', d, rewrites) for d in designs}, designs)
    lines.append(f"本次新增模型调用 {sum(u['calls'] for u in llm.USAGE.values())} 次。")
    out = run_dir / ('rewrite_final.md' if args.final else 'rewrite_dev.md')
    out.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
