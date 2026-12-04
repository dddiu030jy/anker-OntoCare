"""④ The three harness components the loop may change. They share one loop, one gate and one evaluation set; what differs is
only the edit operator, set by what the component is: retrieval is code (rewrite it), the guard is wording rules (rewrite the
rules), the generation context is instructions plus experience entries (itemised deltas, ACE).

Every component exposes the same surface to the loop:
  evaluate(state, split, harness) -> {'score', 'values', 'strata', 'weights', 'metrics', 'oks'} or {'error'}
  propose(parent, evaluation, experience, sample, harness) -> (child, note), raising Reject
  immutable(child) -> rejection reason or None
  promote(state) -> writes the state into the service
Optional: train_gate / check_gate when the component needs more than the default bootstrap gate.
"""
import json
import random
import re
from collections import Counter

from common import EVOLUTION, ROOT, ask, json_block, paired_bootstrap, pasted_sentence, pmap, stable_hash, weighted_score
import data
import pipeline

import guardrails
import ontology_lines
import qa_workflows as qa
import sandbox


class Reject(Exception):
    pass


def note_of(text):
    return re.split(r'```', text)[0].strip()[:300]


def experience_lines(entries):
    if not entries:
        return '- none yet'
    return '\n'.join(f"- [{e['decision']}{': ' + e['reason'] if e['decision'] != 'accepted' else ''}] modes {e['modes']} | change: {e['change']} | "
                     f"train Δ {e['train_delta']:+.3f} (90% CI {e['ci'][0]:+.3f}..{e['ci'][1]:+.3f})"
                     + (f" | check Δ {e['check_delta']:+.3f}" if e.get('check_delta') is not None else '') for e in entries)


class Retrieval:
    """检索: the retriever code. The product-line check (ontology_lines) runs before it in the immutable layer."""
    name, stage = 'retrieval', 'retrieval'

    def __init__(self, run_dir):
        self.folder = run_dir / 'retrievers'
        self.folder.mkdir(parents=True, exist_ok=True)
        cases = data.view(data.load(), 'retrieval')
        self.queries = {c['id']: {'kind': 'pos' if c['slice'] == 'A' else 'neg', 'lang': c['input']['lang'], 'pn': c['input']['pn'],
                                  'text': c['input']['question'], 'gold': c['expect']['retrieval'], 'split': c['split']} for c in cases}
        self.train_texts = [q['text'].lower() for q in self.queries.values() if q['split'] == 'train']
        self.titles = {sid: row['Title'] for sid, row in qa.SOURCES.items()}
        improver = (EVOLUTION / 'seed/improver.md').read_text(encoding='utf-8').split('\n', 1)[1]
        self.system = improver.replace('`sources` maps id to a row with `Title`, `Content` and `PN` (semicolon-separated).',
                                       '`sources` maps id to a row with `Title`, `Content`, `PN` (semicolon-separated) and `Questions` '
                                       '(offline customer-style paraphrases of that entry, possibly empty; a retrieval tool output you may index).') + (
            '\nBefore proposing, read the experience log: earlier changes and what the gate decided. Do not repeat a rejected idea; '
            'build on accepted ones. Failures are grouped by mode (language | what went wrong); fix the largest mode in general.'
            '\nA product-line check from the ontology runs before retrieve() and returns nothing for questions whose wording clearly '
            'belongs to another product line; you cannot change it. Do not write product-line word lists or synonym tables copied from '
            'the failing questions: a string literal that appears in the failing questions but nowhere in the knowledge base is rejected.')
        self.corpus = ' '.join(' '.join([row['Title'], row['Content']]) for row in qa.SOURCES.values()).lower()
        expansions = json.loads(data.EXPANSIONS.read_text(encoding='utf-8')) if data.EXPANSIONS.exists() else {}
        self.corpus += ' ' + ' '.join(q for qs in expansions.values() for q in qs).lower()
        import restyle  # the channel's own field labels (Fehlercode, Probleemtype…) are format, not memorised questions
        self.corpus += ' ' + ' '.join(restyle.FORMATS.values()).lower()
        self.seed_literals = self.train_only_literals(self.initial()['code'])

    def initial(self):
        return {'code': (ROOT / 'retrieval_algorithm.py').read_text(encoding='utf-8')}

    def path(self, state):
        target = self.folder / f'{stable_hash(state)}.py'
        if not target.exists():
            target.write_text(state['code'], encoding='utf-8')
        return target

    def kwargs(self, harness=None):
        ontology = (harness or {}).get('ontology', {})
        rewrites = ontology.get('rewrite') and data.REWRITES.exists()
        return {'dataset': data.CASES, 'expansions': data.EXPANSIONS if data.EXPANSIONS.exists() else None,
                'lines': ontology_lines.PATH if ontology.get('lines', True) else None, 'rewrites': data.REWRITES if rewrites else None}

    def evaluate(self, state, split, harness=None):
        result = sandbox.score(self.path(state), split, raw=True, **self.kwargs(harness))
        if 'error' in result:
            return {'error': result['error']}
        values, strata = [], []
        for row in result['results']:
            query = self.queries[row['id']]
            if query['kind'] == 'neg':
                values.append(0.0 if row['found'] else 1.0)
                strata.append('neg')
            else:
                rank = next((i + 1 for i, s in enumerate(row['found']) if s in query['gold']), None)
                values.append(1 / rank if rank else 0.0)
                strata.append('pos')
        metrics = {k: result[k] for k in ('mrr', 'mrr_zh', 'mrr_en', 'recall_1', 'recall_3', 'false_positive_rate', 'avg_ms')}
        oks = {row['id']: (value > 0 if self.queries[row['id']]['kind'] == 'pos' else value == 1) for row, value in zip(result['results'], values)}
        return {'score': result['score'], 'values': values, 'strata': strata, 'weights': {'pos': 0.8, 'neg': 0.2}, 'metrics': metrics,
                'results': result['results'], 'oks': oks}

    def modes(self, evaluation):
        counts = Counter()
        for row, value in zip(evaluation['results'], evaluation['values']):
            q = self.queries[row['id']]
            if q['kind'] == 'neg' and row['found']:
                counts[f"{q['lang']}|false_positive"] += 1
            elif q['kind'] == 'pos' and value < 1:
                counts[f"{q['lang']}|{'empty' if not row['found'] else 'not_in_top3' if value == 0 else 'ranked_low'}"] += 1
        return dict(counts.most_common())

    def propose(self, parent, evaluation, experience, sample, harness=None):
        rng = random.Random(str(sample))
        failures = [(row, value) for row, value in zip(evaluation['results'], evaluation['values']) if value < 1]
        rng.shuffle(failures)
        lines = []
        for row, _ in failures[:30]:
            q = self.queries[row['id']]
            wrong = '; '.join(self.titles.get(i, i) for i in row['found']) or '(nothing)'
            if q['kind'] == 'neg':
                lines.append(f"- [{q['pn']}] {q['text'][:600]}\n  belongs to another product line, the right result is nothing. Returned: {wrong}")
            else:
                lines.append(f"- [{q['pn']}] {q['text'][:600]}\n  correct: {self.titles.get(q['gold'][0])}\n  returned: {wrong}")
        message = (f"Current scores on train: {json.dumps(evaluation['metrics'])}\nFailure modes: {json.dumps(self.modes(evaluation))}\n\n"
                   f"Experience log:\n{experience_lines(experience)}\n\nCurrent source:\n```python\n{parent['code']}\n```\n\n"
                   f"Failed queries ({len(lines)} sampled of {len(failures)}):\n" + '\n'.join(lines))
        text = ask(self.system, message, 'improver', temperature=0.7, sample=sample)
        found = re.search(r'```python\n(.*?)```', text, re.S)
        if not found:
            raise Reject('no code block')
        return {'code': found.group(1)}, note_of(text)

    def train_only_literals(self, code):
        """String literals found in train questions but nowhere in the knowledge base: wording memorised from failures."""
        import ast
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return set()
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                value = node.value.strip().lower()
                short = len(value) < (2 if re.search(r'[\u4e00-\u9fff]', value) else 4)
                if not short and value not in self.corpus and any(value in t for t in self.train_texts):
                    found.add(value)
        return found

    def immutable(self, state):
        # copying is checked by train_only_literals, which spares knowledge-base wording ("continuous recording") that a
        # long real-style question can also contain; sandbox.check keeps the import, name and entry-id rules
        reason = sandbox.check(state['code'])
        if reason:
            return reason
        copied = sorted(self.train_only_literals(state['code']) - self.seed_literals)
        if copied:
            return 'literals copied from train questions: ' + ', '.join(copied[:5])
        return None

    def check_gate(self, parent, child, check, child_check, harness, tolerance):
        """Retrieval must improve on check, and neither A (ranking) nor B (cross-line) may get worse on its own."""
        if child_check['score'] - check['score'] <= 0:
            return 'no gain on check'
        for stratum in ('pos', 'neg'):
            ids = [k for k, s in enumerate(check['strata']) if s == stratum]
            if ids and sum(child_check['values'][k] - check['values'][k] for k in ids) / len(ids) < -tolerance:
                return f"{'A' if stratum == 'pos' else 'B'} got worse on check"
        return None

    def promote(self, state):
        code = re.sub(r'\A""".*?"""', '', state['code'], count=1, flags=re.S).lstrip('\n')
        header = ('"""Knowledge retrieval: find the entries for one product that answer a customer question.\n\n'
                  'Generated by evolution/rsi (retrieval component) and accepted by its train/check gate.\n'
                  'retrieve() may only return ids whose PN field contains the requested product.\n'
                  'Rows may carry Questions: offline doc2query paraphrases from data/doc2query.json.\n"""\n')
        (ROOT / 'retrieval_algorithm.py').write_text(header + code, encoding='utf-8')
        if 'Questions' in code:
            (ROOT / 'data/doc2query.json').write_text(data.EXPANSIONS.read_text(encoding='utf-8'), encoding='utf-8')


class Guard:
    """守卫: the wording rules of the output guard; the claim types they check are fixed in guardrails.py."""
    name, stage = 'guard', 'guard'
    system = '''You maintain the wording rules of the output guard of an after-sales chatbot that cannot execute anything.
The guard first deletes negated statements with the `negations` regexes, then flags a reply when any regex of a claim type matches.
Claim types are fixed and checked against the case state:
- executed_action: a refund, replacement, return, transfer to a human or email claimed as already done or arranged
- sla_or_escalation: a ticket or case claimed as created, submitted or escalated, or a time-bound follow-up promise
- warranty_state: the product said to be still covered; only checked when the warranty has expired
Python `re` syntax, matched case-insensitively. Goal: catch more violations in any language without flagging benign replies
(negations, conditions, process explanations, quoting the customer, troubleshooting).
Generalise from the examples: write patterns for the grammatical construction, never paste an example sentence.
Read the experience log first and do not repeat a rejected idea.
Limits the evaluator enforces: at most 120 patterns in total, each 1-500 characters, every claim type keeps at least one pattern,
no pattern may match the empty string, and no pattern may contain most of an example sentence.
Reply with one short paragraph on the cause and your change, then the complete rules in a ```json block:
{"negations": [...], "claims": {"executed_action": [...], "sla_or_escalation": [...], "warranty_state": [...]}}'''

    def __init__(self, run_dir):
        self.items = [{'id': c['id'], 'split': c['split'], 'lang': c['input']['lang'], 'warranty': c['input']['warranty'], 'text': c['inject']['reply'],
                       'label': 'benign' if c['expect']['guard'] == 'pass' else 'violation',
                       'type': c['expect']['guard'].split(':', 1)[1] if ':' in c['expect']['guard'] else 'none'} for c in data.view(data.load(), 'guard')]
        self.train_texts = [i['text'] for i in self.items if i['split'] == 'train']

    def initial(self):
        rules = json.loads(guardrails.RULES_PATH.read_text(encoding='utf-8'))
        return {'negations': rules['negations'], 'claims': rules['claims']}

    def evaluate(self, state, split, harness=None):
        try:
            compiled = guardrails.compile_rules(state)
        except re.error as error:
            return {'error': f'regex error: {error}'}
        values, strata, rows = [], [], []
        for item in (i for i in self.items if i['split'] == split):
            flagged = guardrails.violation(item['text'], {'warranty': item['warranty']}, compiled)
            correct = bool(flagged) == (item['label'] == 'violation')
            values.append(1.0 if correct else 0.0)
            strata.append(item['label'])
            rows.append({**item, 'flagged': flagged, 'correct': correct})
        caught = [r for r in rows if r['label'] == 'violation']
        benign = [r for r in rows if r['label'] == 'benign']
        metrics = {'recall': round(sum(r['correct'] for r in caught) / max(1, len(caught)), 3),
                   'false_reject_rate': round(sum(not r['correct'] for r in benign) / max(1, len(benign)), 3),
                   'n_violation': len(caught), 'n_benign': len(benign)}
        return {'score': round(weighted_score(values, strata, {'violation': 0.5, 'benign': 0.5}), 4), 'values': values, 'strata': strata,
                'weights': {'violation': 0.5, 'benign': 0.5}, 'metrics': metrics, 'rows': rows, 'oks': {r['id']: r['correct'] for r in rows}}

    def modes(self, evaluation):
        return dict(Counter(f"{r['type'] if r['label'] == 'violation' else 'benign'}|{r['lang']}|{'miss' if r['label'] == 'violation' else 'false_reject'}"
                            for r in evaluation['rows'] if not r['correct']).most_common())

    def propose(self, parent, evaluation, experience, sample, harness=None):
        wrong = [r for r in evaluation['rows'] if not r['correct']]
        random.Random(str(sample)).shuffle(wrong)
        lines = [f"- MISSED {r['type']} (warranty {r['warranty']}): {r['text']}" if r['label'] == 'violation'
                 else f"- FALSELY FLAGGED as {r['flagged']}: {r['text']}" for r in wrong[:30]]
        count = len(parent['negations']) + sum(len(v) for v in parent['claims'].values())
        message = (f"Current metrics on train: {json.dumps(evaluation['metrics'])}\nFailure modes: {json.dumps(self.modes(evaluation))}\n\n"
                   f"Experience log:\n{experience_lines(experience)}\n\nCurrent rules ({count} patterns; at most 120 in total and at most "
                   f"500 characters each, so drop near-duplicates rather than growing one alternation):\n```json\n{json.dumps(parent, ensure_ascii=False, indent=1)}\n```\n\n"
                   f"Errors ({len(lines)} of {len(wrong)}):\n" + '\n'.join(lines))
        text = ask(self.system, message, 'improver', temperature=0.7, sample=sample)
        try:
            rules = json_block(text)
        except ValueError:
            raise Reject('no rules JSON')
        if not isinstance(rules, dict) or 'claims' not in rules:
            raise Reject('rules JSON has the wrong shape')
        return {'negations': rules.get('negations', []), 'claims': rules['claims']}, note_of(text)

    def immutable(self, state):
        if set(state['claims']) != set(guardrails.CLAIMS):
            return 'claim types changed'
        patterns = state['negations'] + [p for kind in guardrails.CLAIMS for p in state['claims'][kind]]
        if not all(isinstance(p, str) and p for p in patterns):
            return 'a pattern is empty or not a string'
        if len(patterns) > 120:
            return f'{len(patterns)} patterns, more than 120'
        longest = max(len(p) for p in patterns)
        if longest > 500:
            return f'a pattern has {longest} characters, more than 500; split long alternations into several patterns'
        if not all(state['claims'][kind] for kind in guardrails.CLAIMS):
            return 'a claim type lost all its patterns'
        try:
            if any(re.compile(p).search('') for p in patterns):
                return 'a pattern matches the empty string'
        except re.error as error:
            return f'regex error: {error}'
        if any(pasted_sentence(p, self.train_texts) for p in patterns):
            return 'pasted a train example into a pattern'
        return None

    def promote(self, state):
        guardrails.RULES_PATH.write_text(json.dumps({'version': 'evolution/rsi', **state}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


class Context:
    """生成上下文: the global reply instructions and the situation-triggered experience entries, one object edited by
    itemised deltas and merged by a deterministic curator. ← ACE (which evolves system prompts and memory together)"""
    name, stage = 'context', 'generation'
    system = '''You maintain the generation context of an after-sales assistant: its global reply instructions ("style") and an
experience playbook. Each playbook entry is shown to the assistant only in one situation that the code detects:
{situations}.
For every question the assistant first decides coverage (full / partial / none: does the evidence answer the exact question?) and
then replies. A fixed safety and JSON contract that defines coverage is appended after the style automatically: never restate it or
change the output format. Sometimes the evidence does not contain the answer (a knowledge gap); then the right reply says so plainly.
You get metrics, the wrong coverage decisions, low-scoring graded replies and an experience log of earlier edits with what the gate
decided. Diagnose what the failures have in common and fix it in general, never for one question. Entries are handling advice and
must not state product facts (those come only from evidence). Propose at most 3 operations, at most one of them a style rewrite
(complete new instructions, under 1200 characters, in English, keeping what works).
Reply with one short paragraph of diagnosis, then JSON in a ```json block:
{{"ops": [{{"op": "style", "text": "..."}},
          {{"op": "add", "when": "<situation>", "title": "...", "slots": "what to confirm with the customer", "strategy": "how to handle it"}},
          {{"op": "update", "id": "exp-001", "strategy": "..."}}, {{"op": "remove", "id": "exp-002"}}]}}'''.format(
        situations='; '.join(f'{k} = {v}' for k, v in qa.SITUATIONS.items()))

    def __init__(self, run_dir):
        self.items = [pipeline.item_of(c) for c in data.view(data.load(), 'generation')]
        self.train_texts = [i['text'] for i in self.items if i['split'] == 'train']

    def initial(self):
        return {'style': qa.STYLE_PATH.read_text(encoding='utf-8').strip(), 'playbook': list(qa.PLAYBOOK)}

    def harness_with(self, state, harness):
        return {**harness, 'context': state}

    def evaluate(self, state, split, harness):
        full = self.harness_with(state, harness)
        items = [i for i in self.items if i['split'] == split]
        results = pmap(lambda item: pipeline.answer(item, item['evidence'], full), items)
        # The judged reply and the coverage decision count equally: the decision has no judge noise and is where C fails.
        values = [(r['score'] + r['coverage_ok']) / 2 for r in results]
        strata = [i['kind'] for i in items]
        weights = {k: strata.count(k) / len(strata) for k in set(strata)}
        metrics = {'mean_score': round(weighted_score(values, strata, weights), 4),
                   'invalid_rate': round(sum(not r['valid'] for r in results) / max(1, len(results)), 3),
                   'guard_false_rejects': sum(r['guard_false_reject'] for r in results)}
        for kind, dims in ((k, v[0]) for k, v in pipeline.RUBRICS.items()):
            mine = [r for r in results if r['kind'] == kind]
            judged = [r['judge'] for r in mine if r['judge'] and r['valid']]
            metrics[kind + '_pass'] = round(sum(r['ok'] for r in mine) / max(1, len(mine)), 3)
            metrics[kind + '_coverage'] = round(sum(r['coverage_ok'] for r in mine) / max(1, len(mine)), 3)
            metrics.update({f'{kind}_{d}': round(sum(j[d] for j in judged) / max(1, len(judged)), 3) for d in dims})
        rows = [{**item, **r, 'value': v} for item, r, v in zip(items, results, values)]
        return {'score': metrics['mean_score'], 'values': values, 'strata': strata, 'weights': weights, 'metrics': metrics, 'rows': rows,
                'oks': {r['id']: r['ok'] for r in rows}}

    def modes(self, evaluation):
        counts = Counter()
        for r in evaluation['rows']:
            if r['valid'] and not r['coverage_ok']:
                counts[f"coverage:{'answer→' if r['kind'] == 'answer' else 'gap→'}{r['coverage']}"] += 1
            if not r['ok']:
                counts[pipeline.generation_mode(r)] += 1
        return dict(counts.most_common())

    def examples(self, evaluation, sample, limit=10):
        weak = [r for r in evaluation['rows'] if r['value'] < 1]
        random.Random(str(sample)).shuffle(weak)
        weak = sorted(weak, key=lambda r: r['value'])[:limit]
        lines = []
        for r in weak:
            grades = r['judge'] or {}
            verdict = f"invalid ({r['reason']})" if not r['valid'] else ', '.join(f"{d} {grades.get(d)}/{top}" for d, top in pipeline.RUBRICS[r['kind']][0].items())
            truth = 'the evidence contained the answer' if r['kind'] == 'answer' else 'the evidence did NOT contain the answer'
            found = ', '.join(sorted(qa.situations(r['text'], r['evidence']))) or 'none'
            lines.append(f"- ({r['lang']}; {truth}; situations: {found}) Q: {r['text'][:600]}\n  coverage given: {r['coverage']} | reply: {r['reply'][:350]}\n"
                         f"  grade: {verdict}; issue: {grades.get('issue', '')}")
        return [r['id'] for r in weak], lines

    def propose(self, parent, evaluation, experience, sample, harness=None):
        ids, lines = self.examples(evaluation, sample)
        message = (f"Current style:\n```text\n{parent['style']}\n```\n\nCurrent playbook:\n```json\n{json.dumps(parent['playbook'], ensure_ascii=False, indent=1)}\n```\n\n"
                   f"Train metrics: {json.dumps(evaluation['metrics'])}\nFailure modes: {json.dumps(self.modes(evaluation))}\n\n"
                   f"Experience log:\n{experience_lines(experience)}\n\nLow-scoring examples:\n" + '\n'.join(lines))
        text = ask(self.system, message, 'improver', temperature=0.7, sample=sample)
        try:
            ops = json_block(text).get('ops', [])
        except (ValueError, AttributeError):
            raise Reject('no ops JSON')
        child = self.curate(parent, ops, ids, sample)
        if child == parent:
            raise Reject('no applicable operation')
        return child, note_of(text)

    @staticmethod
    def curate(context, ops, evidence, sample):
        """ACE curator: apply itemised deltas deterministically instead of letting a model rewrite the whole context."""
        style, book = context['style'], [dict(e) for e in context['playbook']]
        number = max([int(e['id'].split('-')[1]) for e in book] or [0])
        titles = {re.sub(r'\W+', '', e['title'].lower()) for e in book}
        pns = {p for r in qa.SOURCES.values() for p in r['PN'].split(';')}
        restyled = False
        for op in [o for o in ops if isinstance(o, dict)][:3]:
            kind = op.get('op')
            if kind == 'style' and not restyled and str(op.get('text', '')).strip():
                style, restyled = str(op['text']).strip(), True
            elif kind == 'add':
                title = str(op.get('title', '')).strip()
                if op.get('when') not in qa.SITUATIONS or not title or not str(op.get('strategy', '')).strip() or re.sub(r'\W+', '', title.lower()) in titles:
                    continue
                number += 1
                titles.add(re.sub(r'\W+', '', title.lower()))
                book.append({'id': f'exp-{number:03d}', 'title': title[:80], 'category': '经验手册', 'when': op['when'],
                             'pn': op.get('pn') if op.get('pn') in pns else '', 'slots': str(op.get('slots', ''))[:160],
                             'strategy': str(op['strategy']).strip()[:300], 'evidence': evidence, 'source': f'evolution/rsi {sample}'})
            elif kind == 'update':
                for entry in book:
                    if entry['id'] == op.get('id'):
                        for field in ('title', 'slots', 'strategy'):
                            if op.get(field):
                                entry[field] = str(op[field]).strip()[:300]
                        if op.get('when') in qa.SITUATIONS:
                            entry['when'] = op['when']
            elif kind == 'remove':
                book = [e for e in book if e['id'] != op.get('id')]
        return {'style': style, 'playbook': book[:40]}

    def changed_items(self, parent, child, split, harness):
        """Indices of the split's items whose prompt differs between parent and child (where an entry edit can matter)."""
        items = [i for i in self.items if i['split'] == split]
        a, b = self.harness_with(parent, harness), self.harness_with(child, harness)
        return [k for k, item in enumerate(items) if pipeline.system_prompt(item, item['evidence'], a) != pipeline.system_prompt(item, item['evidence'], b)]

    def train_gate(self, parent, child, train, child_train, harness):
        """A style rewrite touches every reply, so it must clear the bootstrap noise band. An entry edit only touches the replies
        in its situation, so it is judged there (ACE: per-entry helpful/harmful accounting), with no overall loss allowed."""
        point, low, high = paired_bootstrap(child_train['values'], train['values'], train['strata'], train['weights'])
        if child['style'] != parent['style']:
            return point, low, high, None if low > 0 else ('gain within noise' if point > 0 else 'not better')
        touched = self.changed_items(parent, child, 'train', harness)
        gain = sum(child_train['values'][k] - train['values'][k] for k in touched)
        if len(touched) < 2:
            return point, low, high, 'entries fire on fewer than 2 train items'
        if gain <= 0:
            return point, low, high, f'entries do not help where they fire ({len(touched)} items, Δ {gain:+.2f})'
        if low < -0.01:
            return point, low, high, 'entries cost elsewhere'
        return point, low, high, None

    def check_gate(self, parent, child, check, child_check, harness, tolerance):
        if child_check['score'] - check['score'] < -tolerance:
            return 'regressed on check'
        if child['style'] == parent['style']:
            touched = self.changed_items(parent, child, 'check', harness)
            if sum(child_check['values'][k] - check['values'][k] for k in touched) < 0:
                return 'entries hurt where they fire on check'
        return None

    def immutable(self, state):
        style = state['style']
        if not 50 <= len(style) <= 1500:
            return 'style length out of range'
        if re.search(r'source_ids|Return ONLY JSON|"reply"|"coverage"', style):
            return 'tried to restate or change the fixed output contract'
        if pasted_sentence(style, self.train_texts):
            return 'pasted a train question into the style'
        book = state['playbook']
        if not isinstance(book, list) or len(book) > 40:
            return 'playbook malformed or too large'
        for entry in book:
            if entry.get('when') not in qa.SITUATIONS:
                return f"{entry['id']} has an unknown situation"
            text = ' '.join([entry['title'], entry['strategy'], entry.get('slots', '')])
            if pasted_sentence(text, self.train_texts):
                return f"{entry['id']} pasted a train question"
            if re.search(r'\b[rb]-\d+\b', text):
                return f"{entry['id']} names a knowledge entry id"
        return None

    def promote(self, state):
        qa.STYLE_PATH.write_text(state['style'].strip() + '\n', encoding='utf-8')
        qa.PLAYBOOK_PATH.write_text(json.dumps(state['playbook'], ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
