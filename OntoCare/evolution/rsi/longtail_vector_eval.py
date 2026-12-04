"""Offline evaluation of the long-tail vector bypass: keyword only vs vector only vs keyword + vector.

    .venv/bin/python evolution/rsi/longtail_vector_eval.py build   # writes data/longtail_queries.jsonl (DeepSeek, cached)
    .venv/bin/python evolution/rsi/longtail_vector_eval.py run     # tunes the threshold on dev, reads test once

Positives: per long-tail strategy, one Chinese and one English customer-voice question written by the model,
told not to reuse the strategy's match phrases. A question is "hard" when none of the gold strategy's
keywords appears in it anyway, i.e. the keyword channel cannot reach it by construction.
Negatives: slice-A product questions from data/eval_cases.jsonl (main-path troubleshooting, no API cost).
The bypass must not start answering them, so we count questions that the keyword channel left empty and
the bypass filled.
Splits are entry-disjoint (dev 1/3, test 2/3, by a stable hash), so the threshold never sees a test strategy.
The questions are model-written, not real customer mail; treat the result as a synthetic benchmark.
"""
import json
import re
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA, RUNS, ask, json_block, paired_bootstrap, pmap, stable_hash  # noqa: E402

import long_tail_knowledge as lt  # noqa: E402
import vector_index  # noqa: E402

QUERIES = DATA / 'longtail_queries.jsonl'
_scores, _memo = vector_index.scores, {}


def _cached_scores(text, entries, mode='max'):  # embed each question once across the threshold sweep
    if (text, mode) not in _memo:
        _memo[(text, mode)] = _scores(text, entries, mode)
    return _memo[(text, mode)]


vector_index.scores = _cached_scores
BATCH = 10

SYSTEM = """You write realistic after-sales customer messages for a consumer-electronics brand (chargers, robot vacuums, breast pumps, cameras).
For each scenario you get, write two messages a real customer might send: one in Chinese ("zh"), one in English ("en").
Rules:
- Describe the customer's own situation in everyday words, 10-60 characters/words, like a chat or email line.
- Do NOT copy the scenario title or any of its listed match phrases; paraphrase the situation instead.
- Do not mention internal terms such as ontology, slots, strategy or policy IDs.
- The two messages may differ in detail, but both must clearly be about the same scenario.
Return only JSON: {"<scenario id>": {"zh": "...", "en": "..."}, ...} covering every id."""


def split_of(ident):
    return 'dev' if int(stable_hash(ident), 16) % 3 == 0 else 'test'


def first_pn(item):
    return (item.get('pn') or '').split(';')[0].strip() or None


def has_keyword(item, text):
    compact = re.sub(r'\s+', '', text).casefold()
    return any(re.sub(r'\s+', '', k).casefold() in compact for k in item['keywords'] if k.strip())


def build():
    ids = sorted(lt.ENTRIES)
    random.Random(7).shuffle(ids)
    batches = [ids[i:i + BATCH] for i in range(0, len(ids), BATCH)]

    def one(batch):
        scenarios = [{'id': i, 'title': lt.ENTRIES[i]['title'], 'category': lt.ENTRIES[i].get('category'),
                      'match_phrases': lt.ENTRIES[i]['keywords'], 'what_happens': lt.ENTRIES[i]['strategy']} for i in batch]
        return json_block(ask(SYSTEM, json.dumps(scenarios, ensure_ascii=False), role='generator', temperature=0.7))

    rows = []
    for batch, reply in zip(batches, pmap(one, batches)):
        for ident in batch:
            for lang in ('zh', 'en'):
                text = ((reply.get(ident) or {}).get(lang) or '').strip()
                if not text:
                    continue
                item = lt.ENTRIES[ident]
                rows.append({'id': f'{ident}:{lang}', 'gold': ident, 'lang': lang, 'question': text, 'pn': first_pn(item),
                             'split': split_of(ident), 'hard': not has_keyword(item, text), 'origin': 'synthetic:deepseek'})
    QUERIES.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows), encoding='utf-8')
    print(f'{len(rows)} questions from {len(batches)} calls -> {QUERIES}')


def negatives():
    rows = [json.loads(line) for line in (DATA / 'eval_cases.jsonl').open(encoding='utf-8')]
    return [{'id': r['id'], 'question': r['input']['question'], 'pn': r['input'].get('pn'),
             'split': split_of(r['id'])} for r in rows if r['slice'] == 'A']


def ranked(row, method, threshold):
    """Top-3 strategy ids for one question under one method."""
    if method == 'keyword':
        return [i['id'] for i in lt.retrieve(row['question'], pn=row['pn'], vector=False)]
    if method == 'hybrid':
        vector_index.THRESHOLD = threshold
        return [i['id'] for i in lt.retrieve(row['question'], pn=row['pn'], vector=True)]
    # vector only: same product-line filter as the hybrid, no keyword channel
    explicit = {p.upper() for p in re.findall(r'(?i)T[A-Z0-9]{4}', row['question'])} or ({row['pn'].upper()} if row['pn'] else set())
    ok = lambda i: not i.get('pn') or bool(explicit.intersection(i['pn'].upper().split(';')))
    return [i for i, _ in vector_index.search(row['question'], lt.ENTRIES, ok, 3, threshold)]


def evaluate(pos, neg, threshold):
    out = {}
    for method in ('keyword', 'vector', 'hybrid'):
        top = [ranked(r, method, threshold) for r in pos]
        fired = [bool(ranked(r, method, threshold)) for r in neg]
        out[method] = {'r1': [int(t[:1] == [r['gold']]) for t, r in zip(top, pos)],
                       'r3': [int(r['gold'] in t) for t, r in zip(top, pos)], 'fired': fired}
    keyword_fired = out['keyword']['fired']
    for method in ('vector', 'hybrid'):
        out[method]['new_fire'] = [int(f and not k) for f, k in zip(out[method]['fired'], keyword_fired)]
        # app.py drops product-guide matches when the main path already has sources; only a new strategy
        # entry can take over the route (LONG_TAIL_STRATEGY), so that is the firing that matters
        out[method]['new_fire_strategy'] = [int(n and any(not lt.product_guide(lt.ENTRIES[i]) for i in ranked(r, method, threshold)))
                                            for n, r in zip(out[method]['new_fire'], neg)]
    return out


def mean(values):
    return sum(values) / len(values) if values else float('nan')


def summary(pos, neg, result):
    hard = [i for i, r in enumerate(pos) if r['hard']]
    rows = {}
    for method, m in result.items():
        rows[method] = {'R@1': mean(m['r1']), 'R@3': mean(m['r3']),
                        'R@3_hard': mean([m['r3'][i] for i in hard]), 'R@1_hard': mean([m['r1'][i] for i in hard]),
                        'neg_fire': mean(m['fired']), 'neg_new_fire': mean(m.get('new_fire', [0] * len(neg))),
                        'neg_new_fire_strategy': mean(m.get('new_fire_strategy', [0] * len(neg)))}
        for lang in ('zh', 'en'):
            idx = [i for i, r in enumerate(pos) if r['lang'] == lang]
            rows[method][f'R@3_{lang}'] = mean([m['r3'][i] for i in idx])
    return rows


def ci(child, parent, level=0.95):
    diff, low, high = paired_bootstrap(child, parent, ['all'] * len(child), {'all': 1.0}, level=level)
    return {'diff': diff, 'low': low, 'high': high}


def run():
    pos_all = [json.loads(line) for line in QUERIES.open(encoding='utf-8')]
    neg_all = negatives()
    dev = [r for r in pos_all if r['split'] == 'dev'], [r for r in neg_all if r['split'] == 'dev']
    test = [r for r in pos_all if r['split'] == 'test'], [r for r in neg_all if r['split'] == 'test']
    sweep = []
    for threshold in [round(0.40 + 0.025 * k, 3) for k in range(17)]:
        s = summary(*dev, evaluate(*dev, threshold))
        sweep.append({'threshold': threshold, **{f'{m}_{k}': v for m in ('vector', 'hybrid') for k, v in s[m].items()}})
    # rule fixed before looking at test: best hybrid R@3 on dev with at most 5% new firing on dev negatives
    allowed = [s for s in sweep if s['hybrid_neg_new_fire'] <= 0.05]
    chosen = max(allowed, key=lambda s: (s['hybrid_R@3'], s['threshold']))['threshold']
    result = evaluate(*test, chosen)
    report = {'threshold': chosen, 'dev_sweep': sweep, 'sizes': {'dev_pos': len(dev[0]), 'dev_neg': len(dev[1]),
              'test_pos': len(test[0]), 'test_hard': sum(r['hard'] for r in test[0]), 'test_neg': len(test[1])},
              'test': summary(*test, result),
              'test_ci95': {f'hybrid-keyword {k}': ci(result['hybrid'][k], result['keyword'][k]) for k in ('r1', 'r3')}}
    hard = [i for i, r in enumerate(test[0]) if r['hard']]
    report['test_ci95']['hybrid-keyword r3_hard'] = ci([result['hybrid']['r3'][i] for i in hard], [result['keyword']['r3'][i] for i in hard])
    report['test_ci95']['hybrid neg_new_fire'] = ci(result['hybrid']['new_fire'], [0] * len(test[1]))
    report['test_ci95']['hybrid neg_new_fire_strategy'] = ci(result['hybrid']['new_fire_strategy'], [0] * len(test[1]))
    misses = [{'q': r['question'], 'gold': r['gold'], 'hybrid': t} for r, t in
              zip(test[0], [ranked(r, 'hybrid', chosen) for r in test[0]]) if r['gold'] not in t][:15]
    report['sample_misses'] = misses
    fired = [{'q': r['question'][:120], 'pn': r['pn'], 'hybrid': ranked(r, 'hybrid', chosen)}
             for r, f in zip(test[1], result['hybrid']['new_fire']) if f][:15]
    report['sample_new_fires'] = fired
    out = RUNS / 'longtail_vector'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('threshold', 'sizes', 'test', 'test_ci95')}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    {'build': build, 'run': run}[sys.argv[1]]()
