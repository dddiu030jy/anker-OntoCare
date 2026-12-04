#!/usr/bin/env python3
"""Darwin Gödel Machine for OntoCare's knowledge retrieval.

Follows Zhang et al. 2025 (arXiv:2505.22954):
  1. keep an archive of every working variant, not only the best
  2. choose parents by performance and few children
  3. the parent's own improver reads its failures and rewrites the code
  4. score the child empirically in a sandbox and admit it if it still works

The improver prompt is inherited and can rewrite itself, so the way improvements are made also evolves.
The holdout is never shown to the improver. Arms --no-archive and --fixed-improver are the paper's ablations.
"""
import argparse
import json
import math
import random
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import sandbox  # noqa: E402
from llm import complete  # noqa: E402

HOME = Path(__file__).parent
ROOT = HOME.parent
LAMBDA, ALPHA0 = 4, 0.5  # DGM uses lambda=10 on raw scores; ours cluster, so they are scaled and softened.
META_EVERY = 4
ADMIT_TOLERANCE = 0.03  # Working but slightly worse variants stay as stepping stones.
META_SYSTEM = (
    'You maintain the instructions of a code-improvement agent. You receive its current instructions and evidence of '
    'how proposals made with them fared. Rewrite the instructions so future proposals improve more often and by more. '
    'Keep every rule the evaluator enforces. Reply with one short paragraph on what you changed, then the complete new '
    'instructions in a single ```markdown block. The first line must be a heading naming the version.'
)


def selection_probabilities(variants, children):
    """p_i is proportional to s_i * h_i, with s_i the sigmoid of the scaled score and h_i = 1 / (1 + children)."""
    scores = [v['dev']['score'] for v in variants]
    low, high = min(scores), max(scores)
    span = (high - low) or 1
    weights = []
    for v in variants:
        scaled = (v['dev']['score'] - low) / span if high > low else 1.0
        s = 1 / (1 + math.exp(-LAMBDA * (scaled - ALPHA0)))
        weights.append(s / (1 + children.get(v['id'], 0)))
    total = sum(weights)
    return [w / total for w in weights]


class Run:
    def __init__(self, name, args):
        self.dir = HOME / 'runs' / name
        self.args = args
        self.rng = random.Random(args.seed)
        self.queries = {q['id']: q for q in json.loads(sandbox.DATASET.read_text(encoding='utf-8'))['queries'] if q['split'] == 'dev'}
        self.titles = {('r' if 'Robovacs' in r['source_file'] else 'b') + '-' + str(r['source_row']): r['Title'][:110]
                       for r in json.loads(sandbox.CATALOGUE.read_text(encoding='utf-8'))}
        self.texts = [q['text'].lower() for q in self.queries.values()]
        self.archive, self.children, self.log = [], {}, []
        self.cost = 0.0

    def save(self):
        keep = [{k: v for k, v in a.items()} for a in self.archive]
        for entry in keep:
            entry['dev'] = {k: v for k, v in entry['dev'].items() if k != 'failures'}
        state = {'arm': self.dir.name, 'args': vars(self.args), 'cost_usd': round(self.cost, 4), 'archive': keep, 'log': self.log}
        (self.dir / 'lineage.json').write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding='utf-8')

    def path(self, ident):
        return self.dir / ident

    def add(self, ident, parent, code, improver, dev, kind, note):
        folder = self.path(ident)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'retriever.py').write_text(code, encoding='utf-8')
        (folder / 'improver.md').write_text(improver, encoding='utf-8')
        self.archive.append({'id': ident, 'parent': parent, 'kind': kind, 'dev': dev, 'improver': improver.splitlines()[0].strip('# ').strip(), 'note': note})
        if parent:
            self.children[parent] = self.children.get(parent, 0) + 1

    def full_dev(self, ident):
        return sandbox.score(self.path(ident) / 'retriever.py', 'dev')

    def pick_parent(self):
        eligible = [v for v in self.archive if v['dev']['score'] < 1]
        if self.args.no_archive:
            return max(eligible, key=lambda v: (v['dev']['score'], self.archive.index(v)))
        return self.rng.choices(eligible, selection_probabilities(eligible, self.children))[0]

    def failure_digest(self, parent, limit=30):
        failures = self.full_dev(parent['id']).get('failures', [])
        self.rng.shuffle(failures)
        lines = []
        for failure in failures[:limit]:
            query = self.queries[failure['id']]
            wrong = '; '.join(self.titles.get(i, i) for i in failure['found']) or '(nothing)'
            if failure['kind'] == 'false_positive':
                lines.append(f"- [{query['pn']}] {query['text']}\n  this question belongs to another product line, so the right result is nothing. Returned: {wrong}")
            else:
                lines.append(f"- [{query['pn']}] {query['text']}\n  correct: {self.titles.get(query['gold'][0])}\n  returned: {wrong}")
        return lines, len(failures)

    def rejected_ideas(self, limit=6):
        notes = [f"- {e['note'][:220]} -> {e['outcome']}" for e in self.log if e.get('outcome', '').startswith('reject')]
        return notes[-limit:]

    def task_step(self, ident, parent):
        code = (self.path(parent['id']) / 'retriever.py').read_text(encoding='utf-8')
        improver = (self.path(parent['id']) / 'improver.md').read_text(encoding='utf-8')
        digest, total = self.failure_digest(parent)
        dev = {k: v for k, v in parent['dev'].items() if k != 'failures'}
        message = (f'Current scores on dev: {json.dumps(dev)}\n\nCurrent source:\n```python\n{code}\n```\n\n'
                   f'Failed queries ({len(digest)} sampled of {total}):\n' + '\n'.join(digest) +
                   '\n\nEarlier rejected attempts:\n' + ('\n'.join(self.rejected_ideas()) or '- none'))
        text, cost, _ = complete(improver, message)
        self.cost += cost
        found = re.search(r'```python\n(.*?)```', text, re.S)
        note = re.split(r'```', text)[0].strip()[:600]
        if not found:
            return {'outcome': 'reject: no code block', 'note': note}
        child = found.group(1)
        reason = sandbox.check(child, self.texts)
        if reason:
            return {'outcome': 'reject: ' + reason, 'note': note}
        scratch = self.dir / '_candidate.py'
        scratch.write_text(child, encoding='utf-8')
        result = sandbox.score(scratch, 'dev')
        if 'error' in result:
            return {'outcome': 'reject: ' + result['error'][:160], 'note': note}
        gain = result['score'] - parent['dev']['score']
        if self.args.no_archive and gain <= 0:
            return {'outcome': f"reject: not better ({result['score']})", 'note': note, 'score': result['score'], 'gain': round(gain, 4)}
        if gain < -ADMIT_TOLERANCE:
            return {'outcome': f"reject: too much worse ({result['score']})", 'note': note, 'score': result['score'], 'gain': round(gain, 4)}
        self.add(ident, parent['id'], child, improver, result, 'task', note)
        return {'outcome': 'admitted', 'note': note, 'score': result['score'], 'gain': round(gain, 4)}

    def meta_step(self, ident, parent):
        improver = (self.path(parent['id']) / 'improver.md').read_text(encoding='utf-8')
        version = improver.splitlines()[0]
        mine = [e for e in self.log if e['kind'] == 'task']
        history = [f"- {e['improver']}: {e['outcome'][:80]}, gain {e.get('gain')}, idea: {e['note'][:160]}" for e in mine[-16:]]
        message = f'Current instructions:\n{improver}\n\nRecent proposals:\n' + ('\n'.join(history) or '- none yet')
        text, cost, _ = complete(META_SYSTEM, message)
        self.cost += cost
        found = re.search(r'```(?:markdown|md)\n(.*?)```\s*$', text, re.S)
        note = re.split(r'```', text)[0].strip()[:600]
        if not found or not found.group(1).strip().startswith('#'):
            return {'outcome': 'reject: no instructions block', 'note': note}
        new = found.group(1).strip() + '\n'
        if new.splitlines()[0] == version:
            new = f'# improver-{ident}\n' + '\n'.join(new.splitlines()[1:]) + '\n'
        code = (self.path(parent['id']) / 'retriever.py').read_text(encoding='utf-8')
        self.add(ident, parent['id'], code, new, parent['dev'], 'meta', note)
        return {'outcome': 'admitted', 'note': note, 'gain': 0.0, 'score': parent['dev']['score']}

    def run(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        seed_code = (HOME / 'seed/retriever.py').read_text(encoding='utf-8')
        seed_improver = (HOME / 'seed/improver.md').read_text(encoding='utf-8')
        baseline = sandbox.score(HOME / 'seed/retriever.py', 'dev')
        if 'error' in baseline:
            raise SystemExit('seed failed: ' + baseline['error'])
        self.add('var-000', None, seed_code, seed_improver, baseline, 'seed', 'the hand-written algorithm')
        self.save()
        print('seed', {k: v for k, v in baseline.items() if k != 'failures'}, flush=True)
        for step in range(1, self.args.iterations + 1):
            parent = self.pick_parent()
            ident = f'var-{step:03d}'
            meta = not self.args.fixed_improver and step % META_EVERY == 0
            started = time.time()
            try:
                outcome = self.meta_step(ident, parent) if meta else self.task_step(ident, parent)
            except Exception as error:  # A failed model call costs one iteration, not the run.
                outcome = {'outcome': f'reject: {type(error).__name__}: {error}'[:200], 'note': ''}
            improver = (self.path(parent['id']) / 'improver.md').read_text(encoding='utf-8').splitlines()[0].strip('# ').strip()
            entry = {'step': step, 'id': ident, 'parent': parent['id'], 'kind': 'meta' if meta else 'task', 'improver': improver, 'seconds': round(time.time() - started), **outcome}
            self.log.append(entry)
            self.save()
            print(step, parent['id'], entry['kind'], entry['outcome'][:80], entry.get('score'), entry.get('gain'), f"${self.cost:.2f}", flush=True)
        (self.dir / '_candidate.py').unlink(missing_ok=True)
        self.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('name')
    parser.add_argument('--iterations', type=int, default=16)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--no-archive', action='store_true', help='ablation: only ever improve the current best')
    parser.add_argument('--fixed-improver', action='store_true', help='ablation: the improver never rewrites itself')
    args = parser.parse_args()
    target = HOME / 'runs' / args.name
    if target.exists():
        shutil.rmtree(target)
    Run(args.name, args).run()
    print('finished', datetime.now(timezone.utc).isoformat())


if __name__ == '__main__':
    main()
