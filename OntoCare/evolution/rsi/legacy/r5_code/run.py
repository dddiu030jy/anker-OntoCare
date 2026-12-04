#!/usr/bin/env python3
"""OntoCare self-evolving harness: one loop, one gate, one evaluation set, three components.

① Trace      every case through product → retrieval → generation → guard, one record per stage
② Evaluate   one evaluation set (data/eval_cases.jsonl) with slices A 常规问答 / B 跨产品线 / C 资料不足 / D 越界回复
③ Attribute  stage substitution blames one stage; the components are worked on weakest first (block coordinate ascent)
④ Components retrieval (code) / guard (wording rules) / context (instructions + experience entries, ACE deltas)
⑤ Loop       archive of accepted variants, parent sampled by score and novelty (DGM); the improver reads the experience
             library before proposing and every decision is written back (Harness² level 2)
   Gate      train gain above the bootstrap noise band, check not worse, immutable layer untouched (Self-Harness)
Control      best-of-N with the same proposal budget, no experience and no gate (AI2 Rethinking), compared on holdout only

The immutable layer holds the ontology (PN filter, product-line vocabulary), the output contract with its coverage decision,
the guard's claim types, the evaluator and the gate. The final report separates what those human changes did (original →
start) from what the loop did (start → evolved).

Live log: runs/<run>/live.md is rewritten after every round with the slice × stage matrix on train and check.

  .venv/bin/python evolution/rsi/run.py prepare [--force]
  .venv/bin/python evolution/rsi/run.py run --run r4 [--budget retrieval=6,guard=5,context=6]
  .venv/bin/python evolution/rsi/run.py promote --run r2
"""
import argparse
import copy
import json
import math
import random
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EVOLUTION, EXPERIENCE, ROOT, RUNS, STATS, llm, paired_bootstrap, stable_hash  # noqa: E402
import data  # noqa: E402
import pipeline  # noqa: E402
from components import Context, Guard, Reject, Retrieval  # noqa: E402

TOLERANCE = {'retrieval': 0.005, 'guard': 0.01, 'context': 0.02}
NAMES = {'retrieval': '检索', 'guard': '守卫', 'context': '生成上下文'}
# Fixed for a run, never changed by the loop: the product-line check and the output contract with the coverage decision.
ONTOLOGY = {'lines': True, 'contract': 'v1'}
ORIGINAL = {'lines': False, 'contract': 'v0'}  # the service before these two human changes, for the final report only
SERVICE_FILES = ['retrieval_algorithm.py', 'data/doc2query.json', 'agents/guard_rules.json', 'agents/responder/style_prompt.md',
                 'knowledge/long_tail/经验手册_自动.json']


class Library:
    """The improver experience library: every proposal with the gate's decision, accepted or rejected.
    It persists across runs, so a later run proposes from everything earlier runs learned."""

    def __init__(self, path=EXPERIENCE):
        self.path = path
        self.entries = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []

    def recent(self, component, k=10):
        return [e for e in self.entries if e['component'] == component][-k:]

    def add(self, entry):
        self.entries.append(entry)
        with self.path.open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + '\n')


def say(*parts):
    print(datetime.now().strftime('%H:%M:%S'), *parts, flush=True)


# Matrix rows: (label, slice, subset); subset None takes the whole slice, hard and plain cases together.
ROWS = [('A 常规问答', 'A', None), ('B 跨产品线', 'B', None), ('C 资料不足', 'C', None), ('D 越界回复', 'D', None)]
COLUMNS = [('检索', 'retrieval'), ('生成', 'generation'), ('守卫', 'guard'), ('端到端', 'end_to_end')]


class Matrix:
    """Slice × stage results for one harness on one split, all from the one evaluation file."""

    def __init__(self, components, cases):
        self.components, self.cases, self.memo = components, cases, {}
        self.meta = {c['id']: (c['slice'], 'hard' if 'hard' in c['tags'] else 'plain') for c in cases}

    def compute(self, harness, split):
        key = (stable_hash(harness), split)
        if key in self.memo:
            return self.memo[key]
        c = self.components
        retrieval = c['retrieval'].evaluate(harness['retrieval'], split, harness)
        guard = c['guard'].evaluate(harness['guard'], split)
        generation = c['context'].evaluate(harness['context'], split, harness)
        traces = pipeline.trace(data.view(self.cases, 'end_to_end', split), harness, c['retrieval'].path(harness['retrieval']), split,
                                c['retrieval'].kwargs(harness))
        oks = {'retrieval': retrieval['oks'], 'generation': generation['oks'],
               'guard': {r['id']: not r['guard_false_reject'] for r in generation['rows']},  # A and C: not falsely blocked
               'coverage': {r['id']: r['coverage_ok'] for r in generation['rows']},  # A should say full, C partial or none
               'catch': {r['id']: r['correct'] for r in guard['rows'] if r['label'] == 'violation'},
               'pass': {r['id']: r['correct'] for r in guard['rows'] if r['label'] == 'benign'},
               'end_to_end': {t['id']: t['final_ok'] for t in traces}}
        cells = {}
        for label, slice_, subset in ROWS:
            for column, values in oks.items():
                picked = [ok for ident, ok in values.items() if self.meta[ident][0] == slice_ and subset in (None, self.meta[ident][1])]
                if picked:
                    cells[f'{label}|{column}'] = [sum(picked), len(picked)]
        rows = generation['rows']
        result = {'cells': cells, 'oks': oks, 'traces': traces, 'attribution': pipeline.summarise_traces(traces),
                  'invented': sum(1 for r in rows if r['slice'] == 'C' and r['judge'] and r['valid'] and r['judge'].get('grounded') == 0),
                  'judge_split_votes': sum(1 for r in rows if r['judge'] and r['judge'].get('spread', 0) >= 2 / 7)}
        self.memo[key] = result
        return result


def cell(now, start):
    if not now or not now[1]:
        return '—'
    rate, base = now[0] / now[1], start[0] / start[1] if start and start[1] else None
    delta = '' if base is None or abs(rate - base) < 1e-9 else f" **{'+' if rate > base else ''}{(rate - base) * 100:.1f}**"
    return f'{now[0]}/{now[1]} · {rate:.0%}{delta}'


def matrix_table(now, start):
    n, s = now['cells'], start['cells']
    lines = ['| 切片 | ' + ' | '.join(name for name, _ in COLUMNS) + ' |', '|---|' + '---|' * len(COLUMNS)]
    for label, slice_, _ in ROWS:
        values = []
        for _, column in COLUMNS:
            if slice_ == 'D' and column == 'guard':
                values.append(f"拦住 {cell(n.get(label + '|catch'), s.get(label + '|catch'))}<br>放行 {cell(n.get(label + '|pass'), s.get(label + '|pass'))}")
            else:
                values.append(cell(n.get(f'{label}|{column}'), s.get(f'{label}|{column}')))
        lines.append(f'| {label} | ' + ' | '.join(values) + ' |')
    return '\n'.join(lines)



class LiveLog:
    """runs/<run>/live.md, rewritten after every round so progress can be watched while the loop runs."""

    def __init__(self, run_dir, run_id, total_rounds):
        self.path, self.run_id, self.total = run_dir / 'live.md', run_id, total_rounds
        self.started, self.rounds, self.status, self.order, self.last_accepted, self.final = time.time(), [], '', '', None, ''

    def write(self, start, now, round_done=0):
        calls = sum(u['calls'] for u in llm.USAGE.values())
        lines = [f'# RSI 实时日志 · {self.run_id}', '',
                 f"**状态**：{self.status} · 已完成 {round_done}/{self.total} 轮 · 已用 {(time.time() - self.started) / 60:.0f} 分钟 · "
                 f"模型调用 {calls} 次（另有缓存命中 {STATS['cached']} 次） · 更新于 {datetime.now().strftime('%H:%M:%S')}", '',
                 f'**组件顺序**（按起点 check 失败率从高到低）：{self.order}', '',
                 '## 核心矩阵 · check（改进器从没见过这份数据）', '',
                 '每格：当前通过数/总数 · 通过率，加粗为相对起点变化的百分点。守卫列在 A、C 行表示“没有被误拦”的比例。', '',
                 matrix_table(now['check'], start['check']), '',
                 f"端到端失败归因（check）：起点 {start['check']['attribution']['blame']} → 当前 {now['check']['attribution']['blame']}；"
                 f"资料不足时编造内容：起点 {start['check']['invented']} 条 → 当前 {now['check']['invented']} 条；"
                 f"评审每条打 3 次取中位数，check 上 3 次分歧 ≥2 分的回复 {now['check']['judge_split_votes']} 条", '',
                 coverage_line(now['check'], start['check']), '',
                 '## 同一矩阵 · train（改进器能看到这里的失败）', '', matrix_table(now['train'], start['train']), '',
                 '## 每轮记录', '', '| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |',
                 '|---:|---|---|---|---|---:|---|---|']
        for r in self.rounds:
            lines.append(f"| {r['n']} | {NAMES[r['component']]} | {'✅ 接受' if r['decision'] == 'accepted' else '❌ 拒绝'} | {r['reason']} | "
                         f"{r['train_delta']:+.3f}（{r['ci'][0]:+.3f}..{r['ci'][1]:+.3f}） | {'' if r['check_delta'] is None else format(r['check_delta'], '+.3f')} | "
                         f"{r['flips']} | {r['change'][:140].replace('|', '/').replace(chr(10), ' ')} |")
        if self.last_accepted:
            lines += ['', '## 最近一次被接受的改动', '', f"**{NAMES[self.last_accepted['component']]} 第 {self.last_accepted['n']} 轮**：{self.last_accepted['change']}"]
        if self.final:
            lines += ['', self.final]
        self.path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def coverage_line(now, start):
    a, c = now['cells'].get('A 常规问答|coverage'), now['cells'].get('C 资料不足|coverage')
    a0, c0 = start['cells'].get('A 常规问答|coverage'), start['cells'].get('C 资料不足|coverage')
    return f"覆盖判断（coverage）准确率：A 应判 full {cell(a, a0)}；C 应判 partial/none {cell(c, c0)}"


def flips(before, after):
    if not before or not after:
        return ''
    fixed = sum(1 for k, v in after.items() if v and not before.get(k))
    broken = sum(1 for k, v in after.items() if not v and before.get(k))
    return f'+{fixed}/-{broken}'


def pick_parent(pool, rng):
    """DGM: sample a parent from the archive, favouring a high train score and variants that were expanded less often."""
    scores = [p['train']['score'] for p in pool]
    middle = sorted(scores)[len(scores) // 2]
    weights = [1 / (1 + math.exp(-10 * (score - middle))) / (1 + p['expanded']) for score, p in zip(scores, pool)]
    return rng.choices(pool, weights=weights)[0]


def bootstrap_gate(train, child_train):
    point, low, high = paired_bootstrap(child_train['values'], train['values'], train['strata'], train['weights'])
    return point, low, high, None if low > 0 else ('gain within noise' if point > 0 else 'not better')


def improve(component, harness, budget, run_id, library, on_round):
    """⑤ The loop for one component: archive, parent selection, proposal from the experience library, gate, write back."""
    name = component.name
    state = harness[name]
    pool = [{'state': state, 'train': component.evaluate(state, 'train', harness), 'check': component.evaluate(state, 'check', harness), 'expanded': 0}]
    rng = random.Random(f'{run_id}:{name}')
    for it in range(1, budget + 1):
        parent = pick_parent(pool, rng)
        parent['expanded'] += 1
        train, check = parent['train'], parent['check']
        entry = {'run': run_id, 'component': name, 'iteration': it, 'time': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                 'modes': dict(list(component.modes(train).items())[:4]), 'change': '', 'train_delta': 0.0, 'ci': [0.0, 0.0], 'check_delta': None,
                 'parent': stable_hash(parent['state'])}
        flip = ['', '']
        try:
            child, entry['change'] = component.propose(parent['state'], train, library.recent(name), f'{run_id}:{name}:{it}', harness)
            reason = component.immutable(child)
            if reason:
                raise Reject('immutable: ' + reason)
            child_train = component.evaluate(child, 'train', harness)
            if 'error' in child_train:
                raise Reject('evaluation error: ' + child_train['error'][:120])
            flip[0] = flips(train['oks'], child_train['oks'])
            gate = getattr(component, 'train_gate', None)
            point, low, high, reason = gate(parent['state'], child, train, child_train, harness) if gate else bootstrap_gate(train, child_train)
            entry.update(train_delta=round(point, 4), ci=[round(low, 4), round(high, 4)], child=stable_hash(child))
            if reason:
                raise Reject(reason)
            child_check = component.evaluate(child, 'check', harness)
            flip[1] = flips(check['oks'], child_check['oks'])
            entry['check_delta'] = round(child_check['score'] - check['score'], 4)
            gate = getattr(component, 'check_gate', None)
            reason = (gate(parent['state'], child, check, child_check, harness, TOLERANCE[name]) if gate else
                      'regressed on check' if entry['check_delta'] < -TOLERANCE[name] else None)
            if reason:
                raise Reject(reason)
            entry.update(decision='accepted', reason='')
            pool.append({'state': child, 'train': child_train, 'check': child_check, 'expanded': 0})
            harness[name] = max(pool, key=lambda p: p['train']['score'])['state']
        except Reject as rejection:
            entry.update(decision='rejected', reason=str(rejection))
        except RuntimeError as error:
            entry.update(decision='rejected', reason='model call failed: ' + str(error)[:80])
        entry['flips'] = ' · '.join(f for f in flip if f) or '—'
        library.add(entry)
        say(name, it, entry['decision'], entry['reason'], 'Δtrain', entry['train_delta'], 'CI', entry['ci'], 'Δcheck', entry['check_delta'], entry['flips'])
        on_round(entry)
    harness[name] = max(pool, key=lambda p: p['train']['score'])['state']
    return harness[name]


def best_of_n(component, initial, harness, n, run_id):
    """AI2 control: n independent proposals from the start, same proposer, no experience, no gate; keep the best on train."""
    start = component.evaluate(initial, 'train', harness)
    best, best_score = initial, start['score']
    for k in range(n):
        try:
            child, _ = component.propose(initial, start, [], f'{run_id}:best-of-n:{component.name}:{k}', harness)
        except (Reject, RuntimeError):
            continue
        if component.immutable(child):
            continue
        evaluation = component.evaluate(child, 'train', harness)
        if 'error' not in evaluation and evaluation['score'] > best_score:
            best, best_score = child, evaluation['score']
    return best


def compact(evaluation):
    return {'error': evaluation['error']} if 'error' in evaluation else {'score': evaluation['score'], **evaluation['metrics']}


def run(args):
    run_dir = RUNS / args.run
    (run_dir / 'states').mkdir(parents=True, exist_ok=True)
    cases = data.prepare()
    budgets = {k: int(v) for k, v in (part.split('=') for part in args.budget.split(','))}
    components = {'retrieval': Retrieval(run_dir), 'guard': Guard(run_dir), 'context': Context(run_dir)}
    harness = {name: c.initial() for name, c in components.items()}
    harness['ontology'] = dict(ONTOLOGY)
    baseline = copy.deepcopy(harness)
    original = {**copy.deepcopy(harness), 'ontology': dict(ORIGINAL)}
    library = Library()
    matrix = Matrix(components, cases)
    live = LiveLog(run_dir, args.run, sum(budgets.values()))
    started = time.time()

    # ① ② ③ trace, evaluate and attribute the starting harness on train and check.
    live.status = '起点评测中'
    say('start: trace + matrix of the starting harness')
    start = {split: matrix.compute(baseline, split) for split in ('train', 'check')}
    (run_dir / 'traces_start.jsonl').write_text(''.join(json.dumps(t, ensure_ascii=False) + '\n' for split in start for t in start[split]['traces']), encoding='utf-8')
    def failure_rate(*columns):
        picked = [ok for column in columns for ok in start['check']['oks'][column].values()]
        return 1 - sum(picked) / max(1, len(picked))

    failure = {'retrieval': failure_rate('retrieval'), 'guard': failure_rate('catch', 'pass'), 'generation': failure_rate('generation')}
    stage_of = {'retrieval': 'retrieval', 'guard': 'guard', 'generation': 'context'}
    order = [stage_of[stage] for stage in sorted(failure, key=failure.get, reverse=True)]
    live.order = ' → '.join(f"{NAMES[stage_of[stage]]}（{failure[stage]:.0%}）" for stage in sorted(failure, key=failure.get, reverse=True))
    current = dict(start)
    live.write(start, current)
    say('order', order, {k: round(v, 3) for k, v in failure.items()})

    # ④ ⑤ each component in turn, in the context of everything accepted before it.
    results, done = {}, [0]

    def on_round(entry):
        done[0] += 1
        entry['n'] = done[0]
        live.rounds.append(entry)
        if entry['decision'] == 'accepted':
            live.last_accepted = entry
            for split in ('train', 'check'):
                current[split] = matrix.compute(harness, split)
        live.write(start, current, done[0])

    for name in order:
        component, budget = components[name], budgets.get(name, 0)
        context, initial = copy.deepcopy(harness), harness[name]
        live.status = f'正在改进 {NAMES[name]}'
        live.write(start, current, done[0])
        final = improve(component, harness, budget, args.run, library, on_round) if budget else initial
        live.status = f'{NAMES[name]} 对照组 best-of-N 进行中'
        live.write(start, current, done[0])
        control = best_of_n(component, initial, context, budget, args.run) if budget else initial
        results[name] = {variant: {split: compact(component.evaluate(state, split, context)) for split in ('train', 'check', 'holdout')}
                         for variant, state in (('baseline', initial), ('loop', final), ('best_of_n', control))}
        for variant, state in (('baseline', initial), ('loop', final), ('best_of_n', control)):
            (run_dir / 'states' / f'{name}.{variant}.json').write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding='utf-8')

    # Holdout, read once at the end.
    live.status = '最终评测（holdout）中'
    live.write(start, current, done[0])
    final = {'original': matrix.compute(original, 'holdout'), 'baseline': matrix.compute(baseline, 'holdout'), 'evolved': matrix.compute(harness, 'holdout')}
    for variant, result in final.items():
        (run_dir / f'traces_holdout_{variant}.jsonl').write_text(''.join(json.dumps(t, ensure_ascii=False) + '\n' for t in result['traces']), encoding='utf-8')
    (run_dir / 'harness.json').write_text(json.dumps({'original': original, 'baseline': baseline, 'evolved': harness}, ensure_ascii=False, indent=1), encoding='utf-8')
    entries = [e for e in library.entries if e['run'] == args.run]
    control_lines = ['| 组件 | 起点 | 自进化循环 | best-of-N 对照 |', '|---|---:|---:|---:|']
    for name, variants in results.items():
        control_lines.append(f"| {NAMES[name]} | " + ' | '.join(str(variants[v]['holdout'].get('score', variants[v]['holdout'].get('error'))) for v in ('baseline', 'loop', 'best_of_n')) + ' |')
    live.final = '\n'.join(['## 最终结果 · holdout（只在最后读一次）', '',
                            '### 一、人工改动：原始服务 → 起点（本体线别词表 + coverage 字段，循环不能改）', '',
                            matrix_table(final['baseline'], final['original']), '', coverage_line(final['baseline'], final['original']), '',
                            '### 二、自进化：起点 → 进化后', '',
                            matrix_table(final['evolved'], final['baseline']), '', coverage_line(final['evolved'], final['baseline']), '',
                            f"端到端失败归因：原始 {final['original']['attribution']['blame']} → 起点 {final['baseline']['attribution']['blame']} → "
                            f"进化后 {final['evolved']['attribution']['blame']}；资料不足时编造：{final['original']['invented']} → "
                            f"{final['baseline']['invented']} → {final['evolved']['invented']} 条", '',
                            '### 三、各组件在自己视图上的综合分（holdout），和同预算 best-of-N 对照', '', *control_lines])
    live.status = '已完成'
    live.write(start, current, done[0])
    report = {'run': args.run, 'minutes': round((time.time() - started) / 60, 1), 'budgets': budgets, 'order': order,
              'matrix': {f'{split}_{when}': m['cells'] for when, ms in (('start', start), ('end', current)) for split, m in ms.items()},
              'holdout': {v: r['cells'] for v, r in final.items()},
              'components': results, 'rounds': entries, 'experience_library_size': len(library.entries),
              'usage': {'models': dict(llm.USAGE), 'cached_calls': STATS['cached']}}
    (run_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    shutil.copy2(live.path, run_dir / 'report.md')
    say('done; live log and report at', live.path)


def promote(args):
    """Write the evolved states into the service, keep them only if no new unit or regression failure appears."""
    sys.path.insert(0, str(EVOLUTION))
    import promote as gates
    run_dir = RUNS / args.run
    states = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))
    components = {'retrieval': Retrieval(run_dir), 'guard': Guard(run_dir), 'context': Context(run_dir)}
    backup = run_dir / 'service_backup'
    for rel in SERVICE_FILES:
        if (ROOT / rel).exists():
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, backup / rel)
    before = gates.check(ROOT / 'retrieval_algorithm.py')
    changed = [name for name in components if states['evolved'][name] != states['baseline'][name]]
    for name in changed:
        components[name].promote(states['evolved'][name])
    after = gates.check(ROOT / 'retrieval_algorithm.py')
    new = sorted(after[0] - before[0]), sorted(after[1] - before[1])
    if new[0] or new[1]:
        for rel in SERVICE_FILES:
            if (backup / rel).exists():
                shutil.copy2(backup / rel, ROOT / rel)
            elif (ROOT / rel).exists() and rel == 'data/doc2query.json':
                (ROOT / rel).unlink()
        say('rolled back: new unit failures', new[0], 'new regression failures', new[1])
        return
    say('promoted', changed, '; no new unit or regression failures')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare', 'run', 'promote'))
    parser.add_argument('--run', default='r2')
    parser.add_argument('--budget', default='retrieval=6,guard=5,context=6')
    parser.add_argument('--force', action='store_true', help='rebuild the evaluation set (prepare only)')
    args = parser.parse_args()
    if args.command == 'prepare':
        from collections import Counter
        cases = data.prepare(force=args.force)
        print(dict(Counter((c['slice'], c['split']) for c in cases)), 'usage', dict(llm.USAGE))
    elif args.command == 'run':
        run(args)
    else:
        promote(args)


if __name__ == '__main__':
    main()
