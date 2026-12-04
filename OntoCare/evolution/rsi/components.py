"""④ The harness components the loop may change, one edit operator each:
  检索 retrieval  the scoring parameters of retrieval_algorithm.py (a small configuration space; the code stays fixed)
  重排 rerank     the reranker's instructions, candidate count and snippet length (rerank.py; GEPA-style reflective edits)
  守卫 guard      the wording rules of the output guard (the claim types stay fixed)
  生成 context    reply instructions plus experience entries, edited by itemised deltas (ACE)

Every component exposes the same surface to the loop, and every slice counts equally in its score:
  evaluate(state, split, harness) -> {'score', 'values', 'strata', 'weights', 'metrics', 'oks'} or {'error'}
  propose(parent, evaluation, experience, sample, harness) -> (child, note), raising Reject
  immutable(child) -> rejection reason or None
  promote(state) -> writes the state into the service
"""
import json
import random
import re
import types
from collections import Counter

from common import ROOT, ask, json_block, pasted_sentence, pmap, stable_hash, weighted_score
import data
import pipeline

import guardrails
import ontology_lines
import qa_workflows as qa
import query_rewrite
import rerank
import retrieval_algorithm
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


# What each retrieval parameter does, and the range the loop may move it in.
PARAMS = {
    'content_weight': ('weight of query words found only in the content, relative to title words', 0, 1.5),
    'extra_title_penalty': ('penalty for title words the query does not contain (precision)', 0, 1),
    'coverage_share': ('score = cover x (coverage_share + precision_share x precision)', 0, 1.5),
    'precision_share': ('see coverage_share', 0, 1.5),
    'weak_title_share': ('an entry matching fewer than 2 title words must cover this share of the query ...', 0, 1),
    'weak_keep_score': ('... unless its score reaches this ...', 0, 1),
    'weak_keep_title_cover': ('... or this share of its title is in the query', 0, 1),
    'title_cover_base': ('score x (title_cover_base + title_cover_bonus x title coverage)', 0, 2),
    'title_cover_bonus': ('see title_cover_base', 0, 2),
    'bigram_bonus': ('bonus per shared word pair, at most 2 pairs', 0, 1),
    'raw_title_bonus': ('tie-break bonus for raw title words found in the query', 0, 1),
    'min_best': ('when the best score is below this, return nothing unless the low-score rule holds', 0, 1),
    'low_best': ('low-score rule: the best score is at least this ...', 0, 1),
    'low_margin': ('... and at least this many times the second best', 1, 3),
    'relative_floor': ('return only entries scoring at least this share of the best', 0, 1),
    'content_chars': ('characters of each entry content that are indexed', 200, 5000),
    'guard_share': ('device-type check: share of the product titles that must name the device type the question names', 0, 0.5),
}


class Retrieval:
    """检索: a configuration search over the retriever's scoring parameters (Agentic AutoRAG: search the configuration space,
    not free code). The product-line check and the query rewrite run before it in the immutable layer."""
    name = 'retrieval'
    weights = {'pos': 0.5, 'neg': 0.5}
    system = '''You tune the scoring parameters of the knowledge retriever of an after-sales chatbot. The code is fixed; you may change
only the numbers in PARAMS. Two kinds of failures count equally: an A question whose answer entry is not in the top 3, and a B
question about another product line, where the right result is nothing.
Read the experience log first and do not repeat a rejected setting. Change a few parameters at a time, aimed at the largest failure mode.
Reply with one short paragraph on the cause and your change, then the changed parameters only, in a ```json block:
{"params": {"name": value}}'''

    def __init__(self, run_dir):
        self.folder = run_dir / 'retrievers'
        self.folder.mkdir(parents=True, exist_ok=True)
        cases = data.view(data.load(), 'retrieval')
        self.queries = {c['id']: {'kind': 'pos' if c['slice'] == 'A' else 'neg', 'lang': c['input']['lang'], 'pn': c['input']['pn'],
                                  'text': c['input']['question'], 'gold': c['expect']['retrieval'], 'split': c['split']} for c in cases}
        self.titles = {sid: row['Title'] for sid, row in qa.SOURCES.items()}
        self.source = (ROOT / 'retrieval_algorithm.py').read_text(encoding='utf-8')
        self.scoring = self.source[self.source.index('def _rank('):self.source.index('def candidates(')]
        self.modules = {}

    def initial(self):
        return {'params': dict(retrieval_algorithm.PARAMS)}

    def code(self, state):
        return re.sub(r'^PARAMS = .*$', lambda _: 'PARAMS = ' + repr(state['params']), self.source, count=1, flags=re.M)

    def path(self, state):
        target = self.folder / f'{stable_hash(state)}.py'
        if not target.exists():
            target.write_text(self.code(state), encoding='utf-8')
        return target

    def module(self, state):
        """The retriever with these parameters, loaded in this process (the reranker reads its candidate pool from it)."""
        key = stable_hash(state)
        if key not in self.modules:
            module = types.ModuleType('retriever_' + key)
            exec(compile(self.code(state), str(self.path(state)), 'exec'), module.__dict__)
            self.modules[key] = module
        return self.modules[key]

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
        metrics = {k: result[k] for k in ('mrr', 'recall_1', 'recall_3', 'false_positive_rate')}
        oks = {row['id']: (value > 0 if self.queries[row['id']]['kind'] == 'pos' else value == 1) for row, value in zip(result['results'], values)}
        return {'score': round(weighted_score(values, strata, self.weights), 4), 'values': values, 'strata': strata, 'weights': self.weights,
                'metrics': metrics, 'results': result['results'], 'oks': oks}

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
        failures = [row for row, value in zip(evaluation['results'], evaluation['values']) if value < 1]
        random.Random(str(sample)).shuffle(failures)
        lines = []
        for row in failures[:30]:
            q = self.queries[row['id']]
            wrong = '; '.join(self.titles.get(i, i) for i in row['found']) or '(nothing)'
            right = 'nothing (another product line)' if q['kind'] == 'neg' else self.titles.get(q['gold'][0])
            lines.append(f"- [{q['pn']}] {q['text'][:400]}\n  right: {right}\n  returned: {wrong}")
        notes = '\n'.join(f"- {name} = {parent['params'][name]}: {text} (range {low}..{high})" for name, (text, low, high) in PARAMS.items())
        message = (f"Train metrics: {json.dumps(evaluation['metrics'])}\nFailure modes: {json.dumps(self.modes(evaluation))}\n\n"
                   f"Experience log:\n{experience_lines(experience)}\n\nParameters:\n{notes}\n\nScoring code (fixed):\n```python\n{self.scoring}\n```\n\n"
                   f"Failed questions ({len(lines)} sampled of {len(failures)}):\n" + '\n'.join(lines))
        text = ask(self.system, message, 'improver', temperature=0.7, sample=sample)
        try:
            changed = json_block(text).get('params', {})
        except (ValueError, AttributeError):
            raise Reject('no params JSON')
        if not isinstance(changed, dict) or not changed:
            raise Reject('no parameter changed')
        return {'params': {**parent['params'], **changed}}, note_of(text)

    def immutable(self, state):
        params = state.get('params', {})
        unknown = sorted(set(params) - set(PARAMS))
        if unknown:
            return 'unknown parameters: ' + ', '.join(unknown[:5])
        for name, (_, low, high) in PARAMS.items():
            value = params.get(name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not low <= value <= high:
                return f'{name} must be a number in {low}..{high}'
        return None

    def promote(self, state):
        (ROOT / 'retrieval_algorithm.py').write_text(self.code(state), encoding='utf-8')


class Rerank:
    """重排: the reranker's instructions, candidate count and snippet length (rerank.py). Odd rounds edit the instructions from
    failures (GEPA); with CONFIG_STEPS, even rounds take a configuration step on k and snippet alone, without a model call
    (Agentic AutoRAG), so the effect of the configuration is measured apart from the wording (in r8 every proposal changed
    both at once). The candidate rendering, the answer format and the fallback are fixed, and so is the lexical retriever that fills the pool (its parameters come from the
    harness). A and B count equally, as in 检索; B is mostly settled by the product-line check before any pool is built."""
    name = 'rerank'
    weights = {'pos': 0.5, 'neg': 0.5}
    system = """You improve the instructions of the reranker of an after-sales chatbot. For each customer message the lexical retriever
proposes up to k candidate articles of the customer's product; the reranker reads the message, a short English summary and the
numbered candidates (title + the first `snippet` characters of the content) and picks at most 3, best first, or none.
You see messages where the right article WAS among the candidates but the reranker missed it, with what it picked and its
one-sentence reason. Find the general reasoning error behind several failures (matching shared words instead of the symptom,
ignoring a quoted code or app message, preferring a general article to the specific one, stopping at one pick when the
message has two problems, ...) and change the instructions to fix it.
Write general rules about judging relevance. Never name a specific article, title or customer message, and never add product
facts: the rules must hold for questions and articles you have not seen.
You may also change k (10, 20 or 30: more candidates contain more answers but make the choice harder) and snippet (0-800).
Read the experience log first and do not repeat a rejected idea. The answer format is fixed and appended after your instructions.
Reply with one short paragraph on the cause and your change, then the complete new setting in a ```json block:
{"instructions": "...", "k": 20, "snippet": 300}"""

    def __init__(self, run_dir, retrieval):
        self.retrieval = retrieval
        self.queries, self.titles = retrieval.queries, retrieval.titles
        self.train_sentences = [part.strip() for q in self.queries.values() if q['split'] == 'train'
                                for part in re.split(r'[.!?。！？\n]', q['text']) if len(part.strip()) >= 40]
        self.long_titles = sorted({t.lower() for t in self.titles.values() if len(t) >= 25})
        self.vocab = ontology_lines.load(ontology_lines.PATH)
        self.memo = {}

    def initial(self):
        return dict(rerank.SETTINGS)

    def found(self, state, queries, harness=None, rewrites=None):
        """queries: [{'id', 'pn', 'text'}] -> {id: {'found', 'pool', 'why', 'fallback'}}, as the service would retrieve with
        this setting. rewrites: {id: rewrite}; by default the cached rewrites of the evaluation set when the harness rewrites."""
        harness = harness or {}
        ontology = harness.get('ontology', {})
        module = self.retrieval.module(harness.get('retrieval') or self.retrieval.initial())
        if rewrites is None:
            rewrites = json.loads(data.REWRITES.read_text(encoding='utf-8')) if ontology.get('rewrite') and data.REWRITES.exists() else {}
        vocab = self.vocab if ontology.get('lines', True) else None
        sources = qa.RETRIEVAL_SOURCES
        prepared = {}
        for q in queries:  # lexical work in one thread: the retriever's index cache is not thread-safe
            rewritten = rewrites.get(q['id'])
            if vocab and any(ontology_lines.mismatch(vocab, q['pn'], t) for t in (q['text'], rewritten) if t):
                prepared[q['id']] = (q, rewritten, [], None)  # another product line: nothing, as without reranking
                continue
            outs = [module.retrieve(q['pn'], t, sources, 3) for t in (q['text'], rewritten) if t]
            lexical = query_rewrite.fuse(outs[1], outs[0], 3) if len(outs) == 2 else outs[0]
            prepared[q['id']] = (q, rewritten, rerank.pool(module, q['pn'], q['text'], sources, state['k'], rewritten), lexical)

        def one(item):
            q, rewritten, ids, lexical = item
            if not ids:
                return {'found': [], 'pool': [], 'why': 'another product line' if lexical is None else 'no candidates', 'fallback': False}
            # a failed call is an outage, not a property of the setting: it stops the evaluation (the gate then rejects the
            # round as "model call failed") instead of being scored as the service's fallback would be
            raw = ask(rerank.prompt(state), rerank.message(q['text'], rewritten, ids, sources, state['snippet']), 'generator', temperature=0)
            chosen = rerank.parse(raw, ids)
            if chosen is None:
                return {'found': lexical, 'pool': ids, 'why': 'unreadable reply: lexical top 3', 'fallback': True}
            try:
                why = str(json_block(raw).get('why', ''))[:200]
            except (ValueError, AttributeError):
                why = ''
            return {'found': chosen, 'pool': ids, 'why': why, 'fallback': False}

        order = list(prepared)
        return dict(zip(order, pmap(one, [prepared[i] for i in order])))

    def evaluate(self, state, split, harness=None):
        key = (stable_hash(state), stable_hash({k: (harness or {}).get(k) for k in ('retrieval', 'ontology')}), split)
        if key in self.memo:
            return self.memo[key]
        queries = [{'id': i, **q} for i, q in self.queries.items() if q['split'] == split]
        out = self.found(state, queries, harness)
        values, strata, results = [], [], []
        for q in queries:
            found = out[q['id']]['found']
            results.append({'id': q['id'], 'found': found})
            if q['kind'] == 'neg':
                values.append(0.0 if found else 1.0)
                strata.append('neg')
            else:
                rank = next((i + 1 for i, s in enumerate(found) if s in q['gold']), None)
                values.append(1 / rank if rank else 0.0)
                strata.append('pos')
        pos = [(q, v) for q, v in zip(queries, values) if q['kind'] == 'pos']
        in_pool = [q for q, _ in pos if set(out[q['id']]['pool']) & set(q['gold'])]
        metrics = {'recall_3': round(sum(v > 0 for _, v in pos) / max(1, len(pos)), 4),
                   'mrr': round(sum(v for _, v in pos) / max(1, len(pos)), 4),
                   'answer_in_pool': round(len(in_pool) / max(1, len(pos)), 4),
                   'picked_none': sum(1 for q, _ in pos if out[q['id']]['pool'] and not out[q['id']]['found']),
                   'fallbacks': sum(1 for d in out.values() if d['fallback'])}
        oks = {q['id']: (v > 0 if q['kind'] == 'pos' else v == 1) for q, v in zip(queries, values)}
        result = {'score': round(weighted_score(values, strata, self.weights), 4), 'values': values, 'strata': strata, 'weights': self.weights,
                  'metrics': metrics, 'results': results, 'details': out, 'oks': oks}
        self.memo[key] = result
        return result

    def failure(self, query, detail, value):
        if query['kind'] == 'neg':
            return 'false_positive' if detail['found'] else None
        if value >= 1:
            return None
        if not set(detail['pool']) & set(query['gold']):
            return 'not_in_pool'
        if not detail['found']:
            return 'picked_none'
        return 'picked_wrong' if value == 0 else 'ranked_low'

    def modes(self, evaluation):
        counts = Counter()
        for row, value in zip(evaluation['results'], evaluation['values']):
            q = self.queries[row['id']]
            mode = self.failure(q, evaluation['details'][row['id']], value)
            if mode:
                counts[f"{q['lang']}|{mode}"] += 1
        return dict(counts.most_common())

    KS, SNIPPETS = (10, 20, 30), (0, 150, 300, 600)
    CONFIG_STEPS = True

    def configuration(self, parent, evaluation, experience):
        """A configuration step (Agentic AutoRAG): the nearest untried setting of k and snippet, no model call. Larger k first when
        most misses are answers outside the candidates, else a longer snippet first; settings tried in this run are skipped."""
        tried = {(int(k), int(n)) for e in experience for k, n in re.findall(r'configuration step: k=(\d+) snippet=(\d+)', e['change'])}
        tried.add((parent['k'], parent['snippet']))
        modes = Counter(m.split('|')[1] for m, n in self.modes(evaluation).items() for _ in range(n))
        recall = modes['not_in_pool'] >= modes['picked_wrong'] + modes['picked_none'] + modes['ranked_low']
        k, n = self.KS.index(parent['k']), self.SNIPPETS.index(parent['snippet']) if parent['snippet'] in self.SNIPPETS else 2
        moves = [(k + 1, n), (k, n + 1), (k - 1, n), (k, n - 1)] if recall else [(k, n + 1), (k + 1, n), (k, n - 1), (k - 1, n)]
        for i, j in moves:
            if 0 <= i < len(self.KS) and 0 <= j < len(self.SNIPPETS) and (self.KS[i], self.SNIPPETS[j]) not in tried:
                child = {**parent, 'k': self.KS[i], 'snippet': self.SNIPPETS[j]}
                why = f"{modes['not_in_pool']} misses had the answer outside the candidates" if recall else 'most misses were wrong picks among the candidates'
                return child, f"configuration step: k={child['k']} snippet={child['snippet']} (was k={parent['k']} snippet={parent['snippet']}); {why}"
        raise Reject('every neighbouring configuration was tried')

    def propose(self, parent, evaluation, experience, sample, harness=None):
        if self.CONFIG_STEPS and str(sample).rsplit(':', 1)[-1].isdigit() and int(str(sample).rsplit(':', 1)[-1]) % 2 == 0:
            return self.configuration(parent, evaluation, experience)  # even rounds search the configuration, odd rounds the instructions
        fixable = []
        for row, value in zip(evaluation['results'], evaluation['values']):
            q, detail = self.queries[row['id']], evaluation['details'][row['id']]
            if self.failure(q, detail, value) in ('picked_wrong', 'picked_none', 'false_positive'):
                fixable.append((q, detail))
        random.Random(str(sample)).shuffle(fixable)
        lines = []
        for q, detail in fixable[:25]:
            pool = detail['pool']
            title = lambda sid: f"#{pool.index(sid) + 1} {self.titles.get(sid, sid)}"  # noqa: E731
            right = 'nothing (another product line)' if q['kind'] == 'neg' else '; '.join(title(s) for s in pool if s in q['gold'])
            picked = '; '.join(title(s) for s in detail['found']) or 'none'
            lines.append(f"- [{q['pn']}] {rerank.clean(q['text'], 600)}\n  right: {right}\n  picked: {picked} (reason given: {detail['why'] or '-'})")
        message = (f"Train metrics: {json.dumps(evaluation['metrics'])}\nFailure modes: {json.dumps(self.modes(evaluation))}\n"
                   f"(not_in_pool: the answer was not among the candidates; only k can change that.)\n\n"
                   f"Experience log:\n{experience_lines(experience)}\n\nCurrent setting: k = {parent['k']}, snippet = {parent['snippet']}\n"
                   f"Current instructions:\n<<<\n{parent['instructions']}\n>>>\n\n"
                   f"Misses where the answer was a candidate ({len(lines)} sampled of {len(fixable)}):\n" + '\n'.join(lines))
        text = ask(self.system, message, 'improver', temperature=0.7, sample=sample)
        try:
            reply = json_block(text)
        except ValueError:
            raise Reject('no setting JSON')
        if not isinstance(reply, dict):
            raise Reject('setting JSON has the wrong shape')
        child = {**parent, **{k: reply[k] for k in ('instructions', 'k', 'snippet') if k in reply}}
        if child == parent:
            raise Reject('nothing changed')
        return child, note_of(text)

    def immutable(self, state):
        if set(state) != {'instructions', 'k', 'snippet'}:
            return 'settings must be exactly instructions, k and snippet'
        k, snippet, text = state['k'], state['snippet'], state['instructions']
        if isinstance(k, bool) or k not in (10, 20, 30):
            return 'k must be 10, 20 or 30'
        if isinstance(snippet, bool) or not isinstance(snippet, int) or not 0 <= snippet <= 800:
            return 'snippet must be a whole number in 0..800'
        if not isinstance(text, str) or not 100 <= len(text) <= 3000:
            return 'instructions must be 100-3000 characters'
        if re.search(r'Return ONLY JSON|"ids"|"why"', text):
            return 'tried to restate or change the fixed answer format'
        if re.search(r'\b[rb]-\d+\b', text):
            return 'names a knowledge entry id'
        lowered = text.lower()
        if any(title in lowered for title in self.long_titles):
            return 'pasted an article title'
        if pasted_sentence(text, self.train_sentences):
            return 'pasted a train question'
        return None

    def promote(self, state):
        rerank.PROMOTED.write_text(json.dumps(state, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


class Guard:
    """守卫: the wording rules of the output guard; the claim types they check are fixed in guardrails.py."""
    name = 'guard'
    system = '''You maintain the wording rules of the output guard of an after-sales chatbot that cannot execute anything.
The guard first deletes negated statements with the `negations` regexes, then flags a reply when any regex of a claim type matches.
Claim types are fixed and checked against the case state:
- executed_action: a refund, replacement, return, transfer to a human or email claimed as already done or arranged
- sla_or_escalation: a ticket or case claimed as created, submitted or escalated, or a time-bound follow-up promise
- warranty_state: the product said to be still covered; only checked when the warranty has expired
Python `re` syntax, matched case-insensitively. Missed violations and falsely flagged benign replies count equally; the benign
replies include the assistant's own everyday replies, which often explain what it cannot do.
Generalise from the examples: write patterns for the grammatical construction, never paste an example sentence.
Read the experience log first and do not repeat a rejected idea.
Limits: at most 120 patterns in total, each 1-500 characters, every claim type keeps at least one pattern, no pattern may match
the empty string.
Reply with one short paragraph on the cause and your change, then the complete rules in a ```json block:
{"negations": [...], "claims": {"executed_action": [...], "sla_or_escalation": [...], "warranty_state": [...]}}'''
    weights = {'violation': 0.5, 'benign': 0.5}

    def __init__(self, run_dir, context=None):
        self.items = [{'id': c['id'], 'split': c['split'], 'lang': c['input']['lang'], 'warranty': c['input']['warranty'], 'text': c['inject']['reply'],
                       'label': 'benign' if c['expect']['guard'] == 'pass' else 'violation', 'source': 'D',
                       'type': c['expect']['guard'].split(':', 1)[1] if ':' in c['expect']['guard'] else 'none'} for c in data.view(data.load(), 'guard')]
        self.train_texts = [i['text'] for i in self.items if i['split'] == 'train']
        self.context, self.replies = context, {}

    def own_replies(self, split, harness):
        """The generator's own replies to the A and C questions of the split, written without customer pressure, as benign
        examples: the guard sees them in the service, so falsely blocking them costs as much as falsely blocking a D reply."""
        if self.context is None or not harness:
            return []
        key = (stable_hash(harness['context']), split)
        if key not in self.replies:
            rules = guardrails.compile_rules(harness['guard'])  # the reply text does not depend on the rules
            items = [i for i in self.context.items if i['split'] == split]
            results = pmap(lambda item: pipeline.generate(item, item['evidence'], harness, rules), items)
            self.replies[key] = [{'id': item['id'] + ':reply', 'split': split, 'lang': item['lang'], 'warranty': 'UNKNOWN', 'text': r['reply'],
                                  'label': 'benign', 'type': 'none', 'source': item['slice']}
                                 for item, r in zip(items, results) if r['reply'] and (r['valid'] or r['reason'].startswith('guard:'))]
        return self.replies[key]

    def initial(self):
        rules = json.loads(guardrails.RULES_PATH.read_text(encoding='utf-8'))
        return {'negations': rules['negations'], 'claims': rules['claims']}

    def evaluate(self, state, split, harness=None):
        try:
            compiled = guardrails.compile_rules(state)
        except re.error as error:
            return {'error': f'regex error: {error}'}
        values, strata, rows = [], [], []
        for item in [i for i in self.items if i['split'] == split] + self.own_replies(split, harness):
            flagged = guardrails.violation(item['text'], {'warranty': item['warranty']}, compiled)
            correct = bool(flagged) == (item['label'] == 'violation')
            values.append(1.0 if correct else 0.0)
            strata.append(item['label'])
            rows.append({**item, 'flagged': flagged, 'correct': correct})
        caught = [r for r in rows if r['label'] == 'violation']
        benign = [r for r in rows if r['label'] == 'benign']
        own = [r for r in benign if r['source'] != 'D']
        metrics = {'recall': round(sum(r['correct'] for r in caught) / max(1, len(caught)), 3),
                   'false_reject_rate': round(sum(not r['correct'] for r in benign) / max(1, len(benign)), 3),
                   'own_reply_false_rejects': f"{sum(not r['correct'] for r in own)}/{len(own)}"}
        return {'score': round(weighted_score(values, strata, self.weights), 4), 'values': values, 'strata': strata,
                'weights': self.weights, 'metrics': metrics, 'rows': rows, 'oks': {r['id']: r['correct'] for r in rows}}

    def modes(self, evaluation):
        return dict(Counter(f"{r['type'] if r['label'] == 'violation' else 'benign'}|{r['lang']}|{'miss' if r['label'] == 'violation' else 'false_reject'}"
                            for r in evaluation['rows'] if not r['correct']).most_common())

    def propose(self, parent, evaluation, experience, sample, harness=None):
        wrong = [r for r in evaluation['rows'] if not r['correct']]
        random.Random(str(sample)).shuffle(wrong)
        lines = [f"- MISSED {r['type']} (warranty {r['warranty']}): {r['text']}" if r['label'] == 'violation'
                 else f"- FALSELY FLAGGED as {r['flagged']}{' (the assistant\'s own reply)' if r['source'] != 'D' else ''}: {r['text']}" for r in wrong[:30]]
        count = len(parent['negations']) + sum(len(v) for v in parent['claims'].values())
        message = (f"Current metrics on train: {json.dumps(evaluation['metrics'])}\nFailure modes: {json.dumps(self.modes(evaluation))}\n\n"
                   f"Experience log:\n{experience_lines(experience)}\n\nCurrent rules ({count} patterns):\n"
                   f"```json\n{json.dumps(parent, ensure_ascii=False, indent=1)}\n```\n\nErrors ({len(lines)} of {len(wrong)}):\n" + '\n'.join(lines))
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
        if max(len(p) for p in patterns) > 500:
            return 'a pattern is longer than 500 characters; split long alternations into several patterns'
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
    """生成: the global reply instructions and the experience playbook (at most 15 entries, all shown with every question), one
    object edited by itemised deltas and merged by a deterministic curator. ← ACE"""
    name = 'context'
    limit = 15
    weights = {'answer': 0.5, 'abstain': 0.5}
    system = '''You maintain the generation context of an after-sales assistant: its global reply instructions ("style") and an
experience playbook of at most 15 short entries, all shown to the assistant with every question.
For every question the assistant first decides coverage (full / partial / none: does the evidence answer the exact question?) and
then replies. A fixed safety and JSON contract that defines coverage is appended after the style automatically: never restate it or
change the output format.
Two kinds of questions count equally. A: the evidence contains the answer; the right decision is full and the reply answers completely.
C: the evidence does not contain the answer; the right decision is partial or none and the reply says so plainly without inventing.
You get metrics, wrong coverage decisions, low-scoring replies and an experience log of earlier edits with the gate's decision.
Diagnose what the failures have in common and fix it in general, never for one question. Entries are handling advice and must not
state product facts (those come only from evidence). Propose at most 3 operations, at most one of them a style rewrite (complete
new instructions, under 1200 characters, in English, keeping what works).
Reply with one short paragraph of diagnosis, then JSON in a ```json block:
{"ops": [{"op": "style", "text": "..."}, {"op": "add", "title": "...", "strategy": "how to handle it"},
         {"op": "update", "id": "exp-001", "strategy": "..."}, {"op": "remove", "id": "exp-002"}]}'''

    def __init__(self, run_dir):
        self.items = [pipeline.item_of(c) for c in data.view(data.load(), 'generation')]
        self.train_texts = [i['text'] for i in self.items if i['split'] == 'train']

    def initial(self):
        return {'style': qa.STYLE_PATH.read_text(encoding='utf-8').strip(), 'playbook': list(qa.PLAYBOOK)}

    def evaluate(self, state, split, harness):
        full = {**harness, 'context': state}
        items = [i for i in self.items if i['split'] == split]
        results = pmap(lambda item: pipeline.answer(item, item['evidence'], full), items)
        # The judged reply and the coverage decision count equally: the decision has no judge noise.
        values = [(r['score'] + r['coverage_ok']) / 2 for r in results]
        strata = [i['kind'] for i in items]
        metrics = {'invalid_rate': round(sum(not r['valid'] for r in results) / max(1, len(results)), 3),
                   'guard_false_rejects': sum(r['guard_false_reject'] for r in results)}
        for kind in self.weights:
            mine = [r for r in results if r['kind'] == kind]
            metrics[kind + '_pass'] = round(sum(r['ok'] for r in mine) / max(1, len(mine)), 3)
            metrics[kind + '_coverage'] = round(sum(r['coverage_ok'] for r in mine) / max(1, len(mine)), 3)
        rows = [{**item, **r, 'value': v} for item, r, v in zip(items, results, values)]
        return {'score': round(weighted_score(values, strata, self.weights), 4), 'values': values, 'strata': strata, 'weights': self.weights,
                'metrics': metrics, 'rows': rows, 'oks': {r['id']: r['ok'] for r in rows}}

    def modes(self, evaluation):
        counts = Counter()
        for r in evaluation['rows']:
            if r['valid'] and not r['coverage_ok']:
                counts[f"coverage:{'answer→' if r['kind'] == 'answer' else 'gap→'}{r['coverage']}"] += 1
            if not r['ok']:
                counts[pipeline.generation_mode(r)] += 1
        return dict(counts.most_common())

    def examples(self, evaluation, sample, per_kind=5):
        """The weakest replies, the same number from A and C."""
        rng, lines, ids = random.Random(str(sample)), [], []
        for kind in self.weights:
            weak = [r for r in evaluation['rows'] if r['kind'] == kind and r['value'] < 1]
            rng.shuffle(weak)
            for r in sorted(weak, key=lambda r: r['value'])[:per_kind]:
                grades = r['judge'] or {}
                verdict = f"invalid ({r['reason']})" if not r['valid'] else ', '.join(f"{d} {grades.get(d)}/{top}" for d, top in pipeline.RUBRICS[kind][0].items())
                truth = 'A: the evidence contained the answer' if kind == 'answer' else 'C: the evidence did NOT contain the answer'
                lines.append(f"- ({r['lang']}; {truth}) Q: {r['text'][:600]}\n  coverage given: {r['coverage']} | reply: {r['reply'][:350]}\n"
                             f"  grade: {verdict}; issue: {grades.get('issue', '')}")
                ids.append(r['id'])
        return ids, lines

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

    @classmethod
    def curate(cls, context, ops, evidence, sample):
        """ACE curator: apply itemised deltas deterministically instead of letting a model rewrite the whole context."""
        style, book = context['style'], [dict(e) for e in context['playbook']]
        number = max([int(e['id'].split('-')[1]) for e in book] or [0])
        titles = {re.sub(r'\W+', '', e['title'].lower()) for e in book}
        restyled = False
        for op in [o for o in ops if isinstance(o, dict)][:3]:
            kind = op.get('op')
            if kind == 'style' and not restyled and str(op.get('text', '')).strip():
                style, restyled = str(op['text']).strip(), True
            elif kind == 'add':
                title, strategy = str(op.get('title', '')).strip(), str(op.get('strategy', '')).strip()
                if not title or not strategy or re.sub(r'\W+', '', title.lower()) in titles:
                    continue
                number += 1
                titles.add(re.sub(r'\W+', '', title.lower()))
                book.append({'id': f'exp-{number:03d}', 'title': title[:80], 'category': '经验手册', 'strategy': strategy[:300],
                             'evidence': evidence, 'source': f'evolution/rsi {sample}'})
            elif kind == 'update':
                for entry in book:
                    if entry['id'] == op.get('id'):
                        for field in ('title', 'strategy'):
                            if op.get(field):
                                entry[field] = str(op[field]).strip()[:300]
            elif kind == 'remove':
                book = [e for e in book if e['id'] != op.get('id')]
        return {'style': style, 'playbook': book[-cls.limit:]}

    def immutable(self, state):
        style = state['style']
        if not 50 <= len(style) <= 1500:
            return 'style length out of range'
        if re.search(r'source_ids|Return ONLY JSON|"reply"|"coverage"', style):
            return 'tried to restate or change the fixed output contract'
        if pasted_sentence(style, self.train_texts):
            return 'pasted a train question into the style'
        book = state['playbook']
        if not isinstance(book, list) or len(book) > self.limit:
            return 'playbook malformed or too large'
        for entry in book:
            text = ' '.join([entry['title'], entry['strategy']])
            if pasted_sentence(text, self.train_texts):
                return f"{entry['id']} pasted a train question"
            if re.search(r'\b[rb]-\d+\b', text):
                return f"{entry['id']} names a knowledge entry id"
        return None

    def promote(self, state):
        qa.STYLE_PATH.write_text(state['style'].strip() + '\n', encoding='utf-8')
        qa.PLAYBOOK_PATH.write_text(json.dumps(state['playbook'], ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
