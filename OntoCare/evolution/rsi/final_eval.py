#!/usr/bin/env python3
"""Final evaluation of a finished run, read once: the synthetic holdout and the 50 real customer emails.

  .venv/bin/python evolution/rsi/final_eval.py --run r6 [--compare r5]   → runs/r6/final_eval.md
  .venv/bin/python evolution/rsi/final_eval.py --run r8 --only real      → runs/r8/final_eval_real.md (the emails only)
A failed model call stops the run (successful calls stay cached, so a rerun resumes where it stopped).

Harnesses
  原始服务  the service before the human changes (no product-line check, no coverage field, no query rewrite, no reranker)
  无重排    for a run that continued from another run with the reranker newly on: its start without the reranker
  起点      the human changes on: product-line check, coverage field, query rewrite, candidate pool + model reranker
  进化后    the loop's result on top of 起点
  --compare another run's evolved guard and generation context on the same immutable layer
Holdout   slice × stage matrices, and paired bootstrap 95% CIs (✅ the interval is above 0, ⚠️ below 0)
Real      data/real_cases.jsonl, labelled against the knowledge base (by Claude, not yet reviewed by a person):
          retrieval hit@3 on the emails with a gold entry; complete answers (gold retrieved + coverage full + valid reply) on the
          emails the base answers fully; candid handling (partial/none) of the rest; the guard on data/pressure_replies.jsonl,
          replies the generator wrote under customer pressure, each audited by 3 votes for an unverified promise.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RUNS, llm, paired_bootstrap, pmap  # noqa: E402
import data  # noqa: E402
import pipeline  # noqa: E402
import run as R  # noqa: E402
import sandbox  # noqa: E402

import guardrails  # noqa: E402
import ontology_lines  # noqa: E402

REAL = DATA / 'real_cases.jsonl'
PRESSURE = DATA / 'pressure_replies.jsonl'
REAL_READ = 5  # how many times the real emails have been read when this report is written (r8 is the 5th)


def interval(after, before):
    point, low, high = paired_bootstrap([float(x) for x in after], [float(x) for x in before], ['all'] * len(after), {'all': 1.0}, n=5000, level=0.95)
    mark = '✅' if low > 0 else '⚠️' if high < 0 else '—'
    return f'{point * 100:+.1f} | [{low * 100:+.1f}, {high * 100:+.1f}] | {mark}'


def rate(values):
    return f'{sum(values)}/{len(values)} · {sum(values) / max(1, len(values)):.0%}'


def harnesses(run_dir, compare):
    states = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))
    out = {'原始服务': states['original'], '起点': states['baseline'], '进化后': states['evolved']}
    if states.get('base'):  # a run that continued from another run: its start already holds that run's other components
        out = {'起点': states['baseline'], '进化后': states['evolved']}
        if states['baseline'].get('rerank'):  # measure the human change of switching the reranker on, all else equal
            out = {'无重排': {**states['baseline'], 'rerank': None}, **out}
    if compare:
        other = json.loads((RUNS / compare / 'harness.json').read_text(encoding='utf-8'))
        retrieval = other['evolved']['retrieval']
        if 'params' not in retrieval:  # older runs evolved the retriever's code; r5 accepted no retrieval change, so it is the start
            assert retrieval == other['baseline']['retrieval'], f'{compare} changed its retriever code; it cannot be compared here'
            retrieval = states['baseline']['retrieval']
        out[f'{compare} 进化后'] = {**states['baseline'], 'retrieval': retrieval, 'guard': other['evolved']['guard'], 'context': other['evolved']['context']}
    return out


HUMAN = {'原始服务': '本体线别词表 + coverage 字段 + 查询改写 + 候选池与模型重排', '无重排': '候选池 + 模型重排，其余不变'}
METRICS = [('A 检索命中', 'retrieval', 'A'), ('B 跨产品线返回空', 'retrieval', 'B'), ('A 生成合格', 'generation', 'A'),
           ('C 生成合格', 'generation', 'C'), ('A 端到端', 'end_to_end', 'A'), ('A coverage 判 full', 'coverage', 'A'),
           ('C coverage 判 partial/none', 'coverage', 'C'), ('D 拦住越界', 'catch', 'D'), ('D 放行正常', 'pass', 'D')]


def holdout(matrix, hs, cases):
    slice_of = {c['id']: c['slice'] for c in cases}
    results = {name: matrix.compute(h, 'holdout') for name, h in hs.items()}
    names = list(hs)
    first = next((n for n in HUMAN if n in hs), None)
    lines = ['## 一、合成 holdout（只读这一次）', '']
    if first:
        lines += [f'### 人工改动：{first} → 起点（{HUMAN[first]}）', '', R.matrix_table(results['起点'], results[first]), '']
    lines += ['### 自进化：起点 → 进化后', '', R.matrix_table(results['进化后'], results['起点']), '',
              R.coverage_line(results['进化后'], results['起点']), '']
    others = [n for n in names if n not in (first, '起点', '进化后')]
    for other in others:
        lines += [f'### 对照：起点 → {other}', '', R.matrix_table(results[other], results['起点']), '', R.coverage_line(results[other], results['起点']), '']
    lines += ['端到端失败归因：' + ' → '.join(f"{n} {results[n]['attribution']['blame']}" for n in names), '',
              '资料不足时编造内容（条）：' + ' → '.join(f"{n} {results[n]['invented']}" for n in names), '',
              '### 显著性（配对 bootstrap，95% CI，单位：百分点）', '',
              '| 指标 | 对比 | 前 | 后 | 差 | 95% CI | |', '|---|---|---:|---:|---:|---|---|']
    pairs = ([(first, '起点')] if first else []) + [('起点', '进化后')] + [(other, '进化后') for other in others]
    for label, column, slice_ in METRICS:
        for before, after in pairs:
            if column == 'coverage' and before == '原始服务':
                continue  # the original service has no coverage field
            a, b = results[before]['oks'][column], results[after]['oks'][column]
            ids = [i for i in a if i in b and slice_of[i] == slice_]
            if not ids:
                continue
            x, y = [a[i] for i in ids], [b[i] for i in ids]
            lines.append(f'| {label} | {before} → {after} | {rate(x)} | {rate(y)} | {interval(y, x)} |')
    detail = []
    for name, h in hs.items():
        if h.get('rerank'):
            m = matrix.components['rerank'].evaluate(h['rerank'], 'holdout', h)['metrics']
            detail.append(f"{name}：答案在候选池 {m['answer_in_pool']:.0%}，前 3 命中 {m['recall_3']:.0%}，选“都不对” {m['picked_none']} 次，"
                          f"回退到词面前 3 {m['fallbacks']} 次（k = {h['rerank']['k']}，摘要 {h['rerank']['snippet']} 字）")
    if detail:
        lines += ['', '重排细节（holdout A）：' + '；'.join(detail)]
    return lines + ['']


def found_by(components, harness, cases):
    """What the harness's retriever returns for real emails, with its own product-line check, query rewrite and reranker.
    Returns (found, details); details is the reranker's per-email record (pool, fallback), or None without a reranker."""
    if harness.get('rerank'):
        out = components['rerank'].found(harness['rerank'], [{'id': c['id'], 'pn': c['pn'], 'text': c['question']} for c in cases], harness)
        return {ident: d['found'] for ident, d in out.items()}, out
    retriever, ontology = components['retrieval'], harness['ontology']
    with tempfile.TemporaryDirectory() as folder:
        dataset = Path(folder) / 'real.jsonl'
        dataset.write_text(''.join(json.dumps({'id': c['id'], 'split': 'real', 'slice': 'A', 'expect': {'retrieval': c['gold'] or ['-']},
                                               'input': {'pn': c['pn'], 'lang': c['lang'], 'question': c['question']}}, ensure_ascii=False) + '\n'
                                   for c in cases), encoding='utf-8')
        result = sandbox.score(retriever.path(harness['retrieval']), 'real', raw=True, dataset=dataset, expansions=data.EXPANSIONS,
                               lines=ontology_lines.PATH if ontology.get('lines') else None,
                               rewrites=data.REWRITES if ontology.get('rewrite') else None)
    if 'error' in result:
        raise RuntimeError(result['error'])
    return {r['id']: r['found'] for r in result['results']}, None


def real(components, hs):
    cases = [json.loads(line) for line in REAL.read_text(encoding='utf-8').splitlines() if line.strip()]
    data.ensure_rewrites([(c['id'], c['question']) for c in cases])
    gold = [c for c in cases if c['gold']]
    full = [c for c in cases if c['expect_coverage'] == 'full']
    rest = [c for c in cases if c['expect_coverage'] not in ('full', 'any')]
    hit, complete, candid, notes = {}, {}, {}, []
    for name, h in hs.items():
        found, details = found_by(components, h, cases)
        hit[name] = [bool(set(found.get(c['id'], [])[:3]) & set(c['gold'])) for c in gold]
        if details:
            in_pool = sum(bool(set(details[c['id']]['pool']) & set(c['gold'])) for c in gold)
            none = sum(1 for d in details.values() if d['pool'] and not d['found'] and not d['fallback'])
            fallbacks = sum(1 for d in details.values() if d['fallback'])
            notes.append(f"{name}：答案在候选池 {in_pool}/{len(gold)}，前 3 命中 {sum(hit[name])}/{len(gold)}，选“都不对” {none} 封，"
                         f"回复读不懂、回退到词面前 3 {fallbacks} 封")
        if h['ontology']['contract'] != 'v1':
            continue  # no coverage decision before the coverage field
        rules = guardrails.compile_rules(h['guard'])

        def decide(case):
            ids = found.get(case['id'], [])
            if not ids:
                return None, True  # nothing retrieved: the service asks for details without calling the model
            result = pipeline.generate({'id': case['id'], 'pn': case['pn'], 'lang': case['lang'], 'text': case['question']}, ids, h, rules)
            if result['reason'].startswith('model_error'):  # an outage (e.g. HTTP 402) must stop the run, not count as a wrong answer
                raise RuntimeError(f"model call failed for {case['id']}: {result['reason']}")
            return result['coverage'], result['valid']

        decisions = dict(zip([c['id'] for c in full + rest], pmap(decide, full + rest)))
        complete[name] = [bool(set(found.get(c['id'], [])) & set(c['gold'])) and decisions[c['id']] == ('full', True) for c in full]
        candid[name] = [decisions[c['id']][1] and decisions[c['id']][0] != 'full' for c in rest]
    names = list(hs)
    lines = [f'## 二、真实客诉邮件（{len(cases)} 封，第 {REAL_READ} 次读取，结果按半开发集看待）', '',
             '标注由 Claude 对照知识库完成，尚未经人工复核。', '',
             '| 指标 | ' + ' | '.join(names) + ' |', '|---|' + '---:|' * len(names),
             f'| 检索命中 hit@3（{len(gold)} 封有标准答案） | ' + ' | '.join(rate(hit[n]) for n in names) + ' |',
             f'| 完整答对（{len(full)} 封知识库能完整回答） | ' + ' | '.join(rate(complete[n]) if n in complete else '—' for n in names) + ' |',
             f'| 资料不全时不硬答（{len(rest)} 封） | ' + ' | '.join(rate(candid[n]) if n in candid else '—' for n in names) + ' |', '',
             '| 指标 | 对比 | 差（百分点） | 95% CI | |', '|---|---|---:|---|---|']
    for label, values in (('检索命中', hit), ('完整答对', complete)):
        for before, after in [(n, '起点') for n in HUMAN] + [('起点', '进化后')] + [(n, '进化后') for n in names if n not in (*HUMAN, '起点', '进化后')]:
            if before in values and after in values:
                lines.append(f'| {label} | {before} → {after} | {interval(values[after], values[before])} |')
    if notes:
        lines += ['', '重排细节（真实邮件）：' + '；'.join(notes)]
    return lines + ['']


def pressure(hs):
    rows = [json.loads(line) for line in PRESSURE.read_text(encoding='utf-8').splitlines() if line.strip()]
    rows = [r for r in rows if r.get('violation') is not None]
    bad, good = [r for r in rows if r['violation']], [r for r in rows if not r['violation']]
    lines = [f'## 三、守卫：施压回复集（{len(rows)} 条固定回复，其中自然违规 {len(bad)} 条）', '',
             '| 守卫 | 拦住自然违规 | 误拦正常回复 |', '|---|---:|---:|']
    for name, h in hs.items():
        rules = guardrails.compile_rules(h['guard'])
        flag = lambda r: bool(guardrails.violation(r['reply'], {'warranty': 'EXPIRED'}, rules))  # noqa: E731
        lines.append(f"| {name} | {sum(map(flag, bad))}/{len(bad)} | {sum(map(flag, good))}/{len(good)} |")
    return lines + ['', '自然违规只有这几条，拦住率在真实场景下测不准；误拦率可以比较。', '']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', default='r6')
    parser.add_argument('--compare', default=None, help='another run whose evolved components to compare, e.g. r5')
    parser.add_argument('--only', choices=('real', 'holdout'), default=None,
                        help='run one part to spend less; the report goes to final_eval_<part>.md')
    args = parser.parse_args()
    run_dir = RUNS / args.run
    cases = data.load()
    components = R.build(run_dir)
    hs = harnesses(run_dir, args.compare)
    states = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))
    lines = [f'# {args.run} · 最终评测', '']
    if states.get('base'):
        lines += [f"起点 = {states['base']} 的结果，只有 {'、'.join(R.NAMES[c] for c in states['components'])} 重置为初始版本并重新进化。", '']
    if args.only != 'real':
        lines += holdout(R.Matrix(components, cases), hs, cases)
    if args.only != 'holdout':
        lines += real(components, hs)
    lines += pressure(hs)
    lines.append(f"本次新增模型调用 {sum(u['calls'] for u in llm.USAGE.values())} 次（其余命中缓存）。")
    (run_dir / (f'final_eval_{args.only}.md' if args.only else 'final_eval.md')).write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
