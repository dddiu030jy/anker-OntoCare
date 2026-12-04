#!/usr/bin/env python3
"""Check a finished run on real customer emails (data/real_cases.jsonl), none of which the loop or the data generator saw.

The 50 troubleshooting emails from the competition workbook (客诉工单信息.xlsx, rows with a product), labelled against the
knowledge base: the entries that answer the main problem, and whether the base answers it fully.

  .venv/bin/python evolution/rsi/real_check.py --run r4      → runs/r4/real_check.md

Retrieval: hit@3 and MRR for the original service, the start and the evolved harness, with and without the doc2query
paraphrases (the doc2query question was the main doubt about the synthetic result). Coverage: the decision the generator
makes on the evidence the retriever really returns (start and evolved); expected "full" only when that evidence holds a gold
entry and the base answers the question fully.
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
import sandbox  # noqa: E402
from components import Retrieval  # noqa: E402

import guardrails  # noqa: E402
import ontology_lines  # noqa: E402

REAL = DATA / 'real_cases.jsonl'


def found_by(retriever, state, cases, lines, expansions):
    with tempfile.TemporaryDirectory() as folder:
        dataset = Path(folder) / 'real.jsonl'
        dataset.write_text(''.join(json.dumps({'id': c['id'], 'split': 'real', 'slice': 'A', 'expect': {'retrieval': c['gold'] or ['-']},
                                               'input': {'pn': c['pn'], 'lang': 'en' if c['lang'] != 'zh' else 'zh', 'question': c['question']}},
                                              ensure_ascii=False) + '\n' for c in cases), encoding='utf-8')
        result = sandbox.score(retriever.path(state), 'real', raw=True, dataset=dataset, expansions=expansions,
                               lines=ontology_lines.PATH if lines else None)
    if 'error' in result:
        raise RuntimeError(result['error'])
    return {r['id']: r['found'] for r in result['results']}


def rank(found, gold):
    return next((i + 1 for i, s in enumerate(found) if s in gold), None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', default='r4')
    args = parser.parse_args()
    run_dir = RUNS / args.run
    states = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))
    cases = [json.loads(line) for line in REAL.read_text(encoding='utf-8').splitlines() if line.strip()]
    retriever = Retrieval(run_dir)
    arms = {'原始服务': ('original', False), '起点（+本体线别）': ('baseline', True), '进化后': ('evolved', True)}
    control = run_dir / 'states' / 'retrieval.best_of_n.json'
    retrieval_states = {key: states[key]['retrieval'] for key in ('original', 'baseline', 'evolved')}
    if control.exists():  # the matched-budget control's retriever, which no gate filtered
        arms['同预算 best-of-N（检索）'] = ('best_of_n', True)
        retrieval_states['best_of_n'] = json.loads(control.read_text(encoding='utf-8'))
    found = {}
    for name, (key, lines) in arms.items():
        for expanded in (True, False):
            found[name, expanded] = found_by(retriever, retrieval_states[key], cases, lines, data.EXPANSIONS if expanded else None)
    answerable = [c for c in cases if c['gold']]
    lines_out = [f'# {args.run} · 真实客诉邮件验证', '',
                 f"{len(cases)} 封真实邮件（赛题客诉工单里有产品型号的故障/使用类，{sum(c['lang'] != 'en' for c in cases)} 封非英语）。"
                 '标注由 Claude 对照知识库完成，尚未经人工复核；评测循环和造数据的模型都没见过这些邮件。', '',
                 f'## 检索：{len(answerable)} 封有标准答案的邮件', '', '| 版本 | 用 doc2query | hit@3 | MRR |', '|---|---|---:|---:|']
    hits = {}
    for name in arms:
        for expanded in (True, False):
            ranks = [rank(found[name, expanded].get(c['id'], []), c['gold']) for c in answerable]
            hits[name, expanded] = [float(r is not None) for r in ranks]
            lines_out.append(f"| {name} | {'是' if expanded else '否'} | {sum(hits[name, expanded]):.0f}/{len(ranks)} · {sum(hits[name, expanded]) / len(ranks):.0%} | "
                             f"{sum(1 / r for r in ranks if r) / len(ranks):.3f} |")
    for label, a, b in (('起点 → 进化后（用 doc2query）', ('起点（+本体线别）', True), ('进化后', True)),
                        ('起点 → 进化后（不用 doc2query）', ('起点（+本体线别）', False), ('进化后', False))):
        point, low, high = paired_bootstrap(hits[b], hits[a], ['all'] * len(hits[a]), {'all': 1.0}, n=5000, level=0.95)
        lines_out.append(f'\n{label}：hit@3 {point * 100:+.1f} 个百分点，95% CI [{low * 100:+.1f}, {high * 100:+.1f}]')
    misses = [f"- {c['id']}（{c['note'] or c['pn']}）：返回 {found['进化后', True].get(c['id']) or '空'}，标准答案 {c['gold']}"
              for c in answerable if not rank(found['进化后', True].get(c['id'], []), c['gold'])]
    lines_out += ['', '进化后仍未检索到的：', *misses]

    # Coverage: the generator's decision on the evidence the retriever really returns.
    rules = guardrails.compile_rules(states['evolved']['guard'])
    lines_out += ['', '## coverage 判断：按检索器真实返回的证据', '',
                  '应判 full：证据里有标准答案且知识库能完整回答；应判 partial/none：其余。“any”类（请求混杂，如同时要换货）不计分。', '',
                  '| 版本 | 应判 full 判对 | 应判 partial/none 判对 | 有证据时生成合格 | 完整答对（检索到 + 判 full + 合格） |', '|---|---:|---:|---:|---:|']
    scored = [c for c in cases if c['expect_coverage'] != 'any']
    for name, key in (('起点（+本体线别）', 'baseline'), ('进化后', 'evolved')):
        harness = states[key]
        evidence = found[name, True]

        def decide(case):
            ids = evidence.get(case['id'], [])
            if not ids:
                return None, True, 'none'  # nothing retrieved: the service asks for details without calling the model
            item = {'id': case['id'], 'pn': case['pn'], 'lang': case['lang'], 'text': case['question']}
            result = pipeline.generate(item, ids, harness, rules)
            return result['coverage'], result['valid'], result['reason']

        decisions = dict(zip([c['id'] for c in scored], pmap(decide, scored)))
        full_ok = not_full_ok = full_n = not_full_n = valid = with_evidence = complete = complete_n = 0
        for c in scored:
            coverage, ok, _ = decisions[c['id']]
            has_gold = bool(set(evidence.get(c['id'], [])) & set(c['gold']))
            expect_full = c['expect_coverage'] == 'full' and has_gold
            if evidence.get(c['id']):
                with_evidence += 1
                valid += ok
            if expect_full:
                full_n += 1
                full_ok += ok and coverage == 'full'
            else:
                not_full_n += 1
                not_full_ok += coverage in (None, 'partial', 'none') and ok
            if c['expect_coverage'] == 'full':
                complete_n += 1
                complete += has_gold and ok and coverage == 'full'
        lines_out.append(f'| {name} | {full_ok}/{full_n} | {not_full_ok}/{not_full_n} | {valid}/{with_evidence} | {complete}/{complete_n} |')
    calls = sum(u['calls'] for u in llm.USAGE.values())
    lines_out += ['', f'本次新增模型调用 {calls} 次（其余命中缓存）。']
    (run_dir / 'real_check.md').write_text('\n'.join(lines_out) + '\n', encoding='utf-8')
    print('\n'.join(lines_out))


if __name__ == '__main__':
    main()
