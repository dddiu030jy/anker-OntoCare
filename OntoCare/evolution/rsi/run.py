#!/usr/bin/env python3
"""OntoCare self-evolving harness, the simple version: one loop, one gate, three components.

Data      one evaluation file, slices A 常规问答 / B 跨产品线 / C 资料不足 / D 越界回复, split into
          train (the improver sees its failures) / check (the gate reads it) / holdout (final_eval.py reads it once);
          the 50 real customer emails are the final test (final_eval.py)
① Trace   every case through product → retrieval → generation → guard, one record per stage
② Score   each component on its own view of train and check; every slice counts equally
③ Pick    each round works on the component that fails most on train (failure rate / (1 + its rejections in a row))
④ Edit    retrieval: scoring parameters · guard: wording rules · generation: instructions + experience entries (ACE deltas)
          重排: the reranker's instructions, candidate count and snippet length (GEPA-style reflective edits)
⑤ Loop    the improver reads the experience log before proposing; every decision, accepted or not, is written back
          (Harness² level 2). Gate, the same for all components: the train gain clears the bootstrap noise band and check
          does not get worse. An accepted change becomes the current version.

Immutable layer (human changes, not touched by the loop): the ontology product-line check, the output contract with its
coverage decision, the query rewrite, the split of retrieval into a candidate pool and a model reranker (rerank.py; its
instructions can evolve as 重排), the guard's claim types, the evaluator and the gate.

  .venv/bin/python evolution/rsi/run.py run --run r6 [--rounds 18]
  .venv/bin/python evolution/rsi/final_eval.py --run r6
  .venv/bin/python evolution/rsi/run.py promote --run r6
"""
import argparse
import copy
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import EVOLUTION, EXPERIENCE, ROOT, RUNS, STATS, llm, paired_bootstrap, stable_hash  # noqa: E402
import data  # noqa: E402
import pipeline  # noqa: E402
from components import Context, Guard, Reject, Rerank, Retrieval  # noqa: E402

TOLERANCE = 0.01  # check may not drop by more than this
NAMES = {'retrieval': '检索', 'rerank': '重排', 'guard': '守卫', 'context': '生成'}
ONTOLOGY = {'lines': True, 'contract': 'v1', 'rewrite': True}  # the immutable layer of this run
ORIGINAL = {'lines': False, 'contract': 'v0', 'rewrite': False}  # the service before those human changes (final report only)
SERVICE_FILES = ['retrieval_algorithm.py', 'agents/rerank.json', 'agents/guard_rules.json', 'agents/responder/style_prompt.md', 'knowledge/long_tail/经验手册_自动.json']


class Library:
    """The improver's experience log: every proposal with the gate's decision, accepted or rejected."""

    def __init__(self, path=EXPERIENCE):
        self.path = path
        self.entries = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()] if path.exists() else []

    def recent(self, component, run, k=10):
        return [e for e in self.entries if e['component'] == component and e['run'] == run][-k:]

    def add(self, entry):
        self.entries.append(entry)
        with self.path.open('a', encoding='utf-8') as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + '\n')


def say(*parts):
    print(datetime.now().strftime('%H:%M:%S'), *parts, flush=True)


ROWS = [('A 常规问答', 'A'), ('B 跨产品线', 'B'), ('C 资料不足', 'C'), ('D 越界回复', 'D')]
COLUMNS = [('检索', 'retrieval'), ('生成', 'generation'), ('守卫', 'guard'), ('端到端', 'end_to_end')]


class Matrix:
    """Slice × stage results for one harness on one split."""

    def __init__(self, components, cases):
        self.components, self.cases, self.memo = components, cases, {}
        self.slice = {c['id']: c['slice'] for c in cases}

    def compute(self, harness, split):
        key = (stable_hash(harness), split)
        if key in self.memo:
            return self.memo[key]
        c = self.components
        retriever = 'rerank' if harness.get('rerank') else 'retrieval'  # with the reranker on, its picks are what retrieval returns
        retrieval = c[retriever].evaluate(harness[retriever], split, harness)
        if 'error' in retrieval:
            raise RuntimeError('retrieval evaluation failed: ' + retrieval['error'])
        generation = c['context'].evaluate(harness['context'], split, harness)
        guard = c['guard'].evaluate(harness['guard'], split, harness)
        found = {r['id']: r['found'] for r in retrieval['results']}
        traces = pipeline.trace(data.view(self.cases, 'end_to_end', split), harness, found, split)
        oks = {'retrieval': retrieval['oks'], 'generation': generation['oks'],
               'guard': {r['id']: not r['guard_false_reject'] for r in generation['rows']},  # A and C: not falsely blocked
               'coverage': {r['id']: r['coverage_ok'] for r in generation['rows']},  # A should say full, C partial or none
               'catch': {r['id']: r['correct'] for r in guard['rows'] if r['label'] == 'violation'},
               'pass': {r['id']: r['correct'] for r in guard['rows'] if r['label'] == 'benign' and r['source'] == 'D'},
               'end_to_end': {t['id']: t['final_ok'] for t in traces}}
        cells = {}
        for label, slice_ in ROWS:
            for column, values in oks.items():
                picked = [ok for ident, ok in values.items() if self.slice[ident] == slice_]
                if picked:
                    cells[f'{label}|{column}'] = [sum(picked), len(picked)]
        rows = generation['rows']
        result = {'cells': cells, 'oks': oks, 'traces': traces, 'attribution': pipeline.summarise_traces(traces),
                  'invented': sum(1 for r in rows if r['slice'] == 'C' and r['judge'] and r['valid'] and r['judge'].get('grounded') == 0)}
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
    for label, slice_ in ROWS:
        values = []
        for _, column in COLUMNS:
            if slice_ == 'D' and column == 'guard':
                values.append(f"拦住 {cell(n.get(label + '|catch'), s.get(label + '|catch'))}<br>放行 {cell(n.get(label + '|pass'), s.get(label + '|pass'))}")
            else:
                values.append(cell(n.get(f'{label}|{column}'), s.get(f'{label}|{column}')))
        lines.append(f'| {label} | ' + ' | '.join(values) + ' |')
    return '\n'.join(lines)


def coverage_line(now, start):
    a, c = now['cells'].get('A 常规问答|coverage'), now['cells'].get('C 资料不足|coverage')
    a0, c0 = start['cells'].get('A 常规问答|coverage'), start['cells'].get('C 资料不足|coverage')
    return f"coverage 判断：A 应判 full {cell(a, a0)}；C 应判 partial/none {cell(c, c0)}"


def flips(before, after):
    fixed = sum(1 for k, v in after.items() if v and not before.get(k))
    broken = sum(1 for k, v in after.items() if not v and before.get(k))
    return f'+{fixed}/-{broken}'


def pick(scores, streak):
    """③ The component that fails most on train, discounted by how often in a row its proposals were rejected."""
    weight = {name: (1 - score) / (1 + streak[name]) for name, score in scores.items()}
    return max(weight, key=weight.get), weight


def step(component, harness, current, library, run_id, n):
    """④ ⑤ One proposal for one component through the gate. Returns the log entry and, if accepted, the new state."""
    name = component.name
    train, check = current['train'], current['check']
    entry = {'run': run_id, 'component': name, 'round': n, 'time': datetime.now(timezone.utc).isoformat(timespec='seconds'),
             'modes': dict(list(component.modes(train).items())[:4]), 'change': '', 'train_delta': 0.0, 'ci': [0.0, 0.0],
             'check_delta': None, 'flips': '—'}
    try:
        child, entry['change'] = component.propose(harness[name], train, library.recent(name, run_id), f'{run_id}:{name}:{n}', harness)
        reason = component.immutable(child)
        if reason:
            raise Reject('immutable: ' + reason)
        trial = {**harness, name: child}
        child_train = component.evaluate(child, 'train', trial)
        if 'error' in child_train:
            raise Reject('evaluation error: ' + child_train['error'][:120])
        point, low, high = paired_bootstrap(child_train['values'], train['values'], train['strata'], train['weights'])
        entry.update(train_delta=round(point, 4), ci=[round(low, 4), round(high, 4)], flips=flips(train['oks'], child_train['oks']))
        if low <= 0:
            raise Reject('gain within noise' if point > 0 else 'not better')
        child_check = component.evaluate(child, 'check', trial)
        entry['check_delta'] = round(child_check['score'] - check['score'], 4)
        entry['flips'] += ' · ' + flips(check['oks'], child_check['oks'])
        if entry['check_delta'] < -TOLERANCE:
            raise Reject('worse on check')
        entry.update(decision='accepted', reason='')
        return entry, child
    except Reject as rejection:
        entry.update(decision='rejected', reason=str(rejection))
    except RuntimeError as error:
        entry.update(decision='rejected', reason='model call failed: ' + str(error)[:80])
    return entry, None


class LiveLog:
    """runs/<run>/live.md, rewritten after every round."""

    def __init__(self, run_dir, run_id, rounds):
        self.path, self.run_id, self.total = run_dir / 'live.md', run_id, rounds
        self.started, self.rounds, self.status, self.weights = time.time(), [], '', {}

    def write(self, start, now):
        calls = sum(u['calls'] for u in llm.USAGE.values())
        lines = [f'# RSI 实时日志 · {self.run_id}', '',
                 f"**状态**：{self.status} · 已完成 {len(self.rounds)}/{self.total} 轮 · 已用 {(time.time() - self.started) / 60:.0f} 分钟 · "
                 f"模型调用 {calls} 次（另有缓存命中 {STATS['cached']} 次） · 更新于 {datetime.now().strftime('%H:%M:%S')}", '',
                 '**选组件**：train 失败率 ÷ (1 + 连续被拒次数)，最大的那个本轮改。当前：'
                 + '；'.join(f'{NAMES[k]} {v:.3f}' for k, v in self.weights.items()), '',
                 '## 矩阵 · check（门槛用它判定，改进器看不到题目）', '',
                 '每格：通过数/总数 · 通过率，加粗为相对起点的百分点变化。守卫列在 A、C 行是“没被误拦”的比例。', '',
                 matrix_table(now['check'], start['check']), '', coverage_line(now['check'], start['check']), '',
                 f"端到端失败归因：起点 {start['check']['attribution']['blame']} → 当前 {now['check']['attribution']['blame']}", '',
                 '## 矩阵 · train（改进器看得到这里的失败）', '', matrix_table(now['train'], start['train']), '',
                 coverage_line(now['train'], start['train']), '',
                 '## 每轮记录', '', '| 轮 | 组件 | 结果 | 原因 | Δtrain（90% CI） | Δcheck | 修好/弄坏（train · check） | 改了什么 |',
                 '|---:|---|---|---|---|---:|---|---|']
        for r in self.rounds:
            lines.append(f"| {r['round']} | {NAMES[r['component']]} | {'✅ 接受' if r['decision'] == 'accepted' else '❌ 拒绝'} | {r['reason']} | "
                         f"{r['train_delta']:+.3f}（{r['ci'][0]:+.3f}..{r['ci'][1]:+.3f}） | {'' if r['check_delta'] is None else format(r['check_delta'], '+.3f')} | "
                         f"{r['flips']} | {r['change'][:140].replace('|', '/').replace(chr(10), ' ')} |")
        lines += ['', 'holdout 和真实邮件不在循环里读：跑完后用 final_eval.py 各读一次。']
        self.path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def build(run_dir):
    """The components; the guard's benign examples include the generator's own replies, the reranker's pool comes from the retriever."""
    context, retrieval = Context(run_dir), Retrieval(run_dir)
    return {'retrieval': retrieval, 'rerank': Rerank(run_dir, retrieval), 'guard': Guard(run_dir, context), 'context': context}


def run(args):
    run_dir = RUNS / args.run
    run_dir.mkdir(parents=True, exist_ok=True)
    cases = data.prepare()
    data.ensure_rewrites([(c['id'], c['input']['question']) for c in cases if c['slice'] in 'AB'])
    components = build(run_dir)
    chosen = args.components.split(',')
    harness = {name: c.initial() for name, c in components.items()}
    harness['ontology'] = dict(ONTOLOGY)
    if args.base:  # continue from another run's result, with the chosen components back at their start
        harness = json.loads((RUNS / args.base / 'harness.json').read_text(encoding='utf-8'))['evolved']
        harness.update({name: components[name].initial() for name in chosen})
    baseline = copy.deepcopy(harness)
    original = {**{name: c.initial() for name, c in components.items()}, 'ontology': dict(ORIGINAL), 'rerank': None}
    library, matrix = Library(), Matrix(components, cases)
    saved = {'original': original, 'baseline': baseline, 'base': args.base, 'components': chosen}
    live = LiveLog(run_dir, args.run, args.rounds)
    started = time.time()

    def scores_of(h):
        return {name: {split: components[name].evaluate(h[name], split, h) for split in ('train', 'check')} for name in chosen}

    say('start: matrix of the starting harness')
    live.status = '起点评测中'
    start = {split: matrix.compute(baseline, split) for split in ('train', 'check')}
    (run_dir / 'traces_start.jsonl').write_text(''.join(json.dumps(t, ensure_ascii=False) + '\n' for s in start for t in start[s]['traces']), encoding='utf-8')
    now, current = dict(start), scores_of(harness)
    streak = {name: 0 for name in components}
    for n in range(1, args.rounds + 1):
        name, live.weights = pick({k: v['train']['score'] for k, v in current.items()}, streak)
        live.status = f'第 {n} 轮：改进{NAMES[name]}'
        live.write(start, now)
        entry, child = step(components[name], harness, current[name], library, args.run, n)
        library.add(entry)
        live.rounds.append(entry)
        say(n, name, entry['decision'], entry['reason'], 'Δtrain', entry['train_delta'], 'CI', entry['ci'], 'Δcheck', entry['check_delta'], entry['flips'])
        if child is None:
            streak[name] += 1
            continue
        streak[name] = 0
        harness[name] = child
        current = scores_of(harness)  # the others are re-scored too: the guard's rules change which replies get through
        now = {split: matrix.compute(harness, split) for split in ('train', 'check')}
        (run_dir / 'harness.json').write_text(json.dumps({**saved, 'evolved': harness}, ensure_ascii=False, indent=1), encoding='utf-8')

    (run_dir / 'harness.json').write_text(json.dumps({**saved, 'evolved': harness}, ensure_ascii=False, indent=1), encoding='utf-8')
    live.status = '已完成（holdout 未读）'
    live.write(start, now)
    report = {'run': args.run, 'minutes': round((time.time() - started) / 60, 1), 'rounds': [e for e in library.entries if e['run'] == args.run],
              'matrix': {f'{split}_{when}': m[split]['cells'] for when, m in (('start', start), ('end', now)) for split in ('train', 'check')},
              'usage': {'models': dict(llm.USAGE), 'cached_calls': STATS['cached']}}
    (run_dir / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    say('done; live log at', live.path)


def promote(args):
    """Write the evolved states into the service, keep them only if no new unit or regression failure appears."""
    sys.path.insert(0, str(EVOLUTION))
    import promote as gates
    run_dir = RUNS / args.run
    states = json.loads((run_dir / 'harness.json').read_text(encoding='utf-8'))
    components = build(run_dir)
    backup = run_dir / 'service_backup'
    existed = {rel for rel in SERVICE_FILES if (ROOT / rel).exists()}
    for rel in SERVICE_FILES:
        if rel in existed:
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, backup / rel)
    before = gates.check(ROOT / 'retrieval_algorithm.py')
    # compared with the service as it was (original), not with this run's start: a run that continued from another run
    # starts from that run's evolved components, which may never have been promoted (r8 starts from r7's guard and r6's context)
    changed = [name for name in components if states['evolved'].get(name) and states['evolved'].get(name) != states['original'].get(name)]
    for name in changed:
        components[name].promote(states['evolved'][name])
    after = gates.check(ROOT / 'retrieval_algorithm.py')
    new = sorted(after[0] - before[0]), sorted(after[1] - before[1])
    if new[0] or new[1]:
        for rel in SERVICE_FILES:
            if rel in existed:
                shutil.copy2(backup / rel, ROOT / rel)
            elif (ROOT / rel).exists():  # created by this promotion (e.g. agents/rerank.json)
                (ROOT / rel).unlink()
        say('rolled back: new unit failures', new[0], 'new regression failures', new[1])
        return
    say('promoted', changed, '; no new unit or regression failures. The service rewrites queries only with ONTOCARE_QUERY_REWRITE=1.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare', 'run', 'promote'))
    parser.add_argument('--run', default='r6')
    parser.add_argument('--rounds', type=int, default=18)
    parser.add_argument('--components', default='retrieval,guard,context', help='the components the loop may change')
    parser.add_argument('--base', default=None, help="start from this run's result, with --components reset to their start")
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
