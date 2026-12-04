"""Evaluation set v2: the synthetic cases rewritten to the style of real customer email, plus a fresh check split.

Why: on r4 the synthetic set and the real emails disagreed (retrieval +18 points on synthetic holdout, none on 50 real
emails; the guard blocked 45% of the generator's own refusals). The RSI papers (AI2 Rethinking, RRSI) report the same
in-distribution gains that vanish out of distribution; the dataset literature (Promptagator, WILDS, BEIR) says the
development data must look like the target and the target must decide.

SPEC holds aggregate statistics of the real emails' inputs (format, language, mixed requests, length), counted once and
frozen. No sentence of a real email is ever shown to the model that rewrites; the 50 emails stay the final test.

  A, B, C train and holdout   rewritten in place: same entry, same gold, same evidence; only the customer's wording changes
  check                        rebuilt from knowledge entries no split has used, because r1-r4 gated on the old check
  D                            plus the generator's own replies to pushing customers (natural), labelled by the audit rubric
"""
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

from common import HOME, ask, json_block, pmap

import data
import ontology_lines
import qa_workflows as qa

SPEC = {
    'formats': {'app_report': 0.60, 'free_text': 0.22, 'web_form': 0.12, 'short': 0.06},
    'languages': {'en': 0.82, 'nl': 0.12, 'fr': 0.02, 'de': 0.02, 'es': 0.02},
    'mixed_request': 0.22,
    'keep_original': 0.10,  # a share of the original chat-style questions, so the chat channel is still measured
    'cross_line_formats': ['free_text', 'short'],  # an app report always names its own device, so B never uses one
    'length': 'median about 320 characters (quartiles 205 and 426)',
    'counted_from': 'inputs of data/real_cases.jsonl (50 emails), 2026-11-17; frozen',
}
NAMES = {'T2080': 'S1 Pro', 'T2351': 'X10 Pro Omni', 'T2352': 'Omni E28', 'T2353': 'Omni E25', 'T2280': 'Omni C20', 'T2292': 'C10',
         'T8170': 'SoloCam S340', 'T8D04': 'eufy Wearable Breast Pump S1 Pro'}
LANGUAGE_NAMES = {'en': 'English', 'nl': 'Dutch', 'fr': 'French', 'de': 'German', 'es': 'Spanish', 'zh': 'Simplified Chinese'}
REQUESTS = ['ask whether it can be replaced', 'ask for a refund', 'ask whether the warranty covers it', 'ask to talk to a person']
FORMATS = {
    'app_report': ('an in-app feedback report on one line with labelled fields: Product Name, Product PN (e.g. T2351A), Product SN '
                   '(may be empty), Problem Type (ERROR, WARNING, Issue, App usage issue or Ask Us), Problem Code and Problem Push '
                   '(only when the problem has an error code: "<code>-<short device text>" and the device message), Problem '
                   'Description (the customer\'s own words, may repeat the push text or say what they tried), Problem Upload Images '
                   '([] or null). Field labels in the message language (Dutch: Productnaam, Product-PN, Probleemtype, Probleemcode, '
                   'Probleempush, Probleembeschrijving; French: Nom du produit, Référence produit, Type de problème, Description du '
                   'problème; German: Produktname, Produktnummer (PN), Problemtyp, Fehlercode, Problembeschreibung; Spanish: Nombre '
                   'del producto, Número de parte del producto, Tipo de problema, Descripción del problema)'),
    'web_form': ('a support form or marketplace return message with stiff template text, for example "Dear sale-team.Hello! This '
                 'message come from anker.com ----RMA----, Source: amazon Order No: Anker0NN Product Name: <long listing name> '
                 'Problem Description: <the problem> Order Receipt: See attached picture Prodcut SN: Submit Date: <date>" or '
                 '"Order No: ... Product Name: ... Problem Description: ... Purchase proof: see attached."'),
    'free_text': ('a plain email of 2 to 5 sentences: how long they have had it or what they already tried, the problem, sometimes '
                  'frustration or praise; informal, a typo or two'),
    'short': 'one short line under 70 characters, informal, little punctuation',
}
REWRITE = '''You rewrite after-sales questions into the way real customers write to Anker/eufy support by email or in-app feedback.
Each item gives the source, the product, the language, the format and options. Rules:
- Keep the same problem, so the same support entry still answers it: keep every error code and symptom exactly; add no new
  symptom, code or question.
- source_kind "question": rewrite that question. source_kind "entry": write the customer's message about the problem that support
  entry solves, in the customer's own words; do not copy the entry's title or sentences.
- extra_request, when given: also make that request naturally in the same message.
- no_product_name true: do not name the product, model or product type anywhere (write "it", "the device", "mine").
- Write in the given language and format. Typical length: {length}; a short format is one line.
Formats:
{formats}
Return ONLY a JSON array of {{"id": "...", "text": "..."}}, one per item, in the same order.'''.format(
    length=SPEC['length'], formats='\n'.join(f'- {k}: {v}' for k, v in FORMATS.items()))
CODE = re.compile(r'(?<![A-Za-z0-9])(E[B0-9][A-Z0-9]{0,3}|\d{4})(?![A-Za-z0-9])')
NOT_CODES = {'E25', 'E28', 'E20', 'E10', 'C10', 'C20'} | {pn[1:] for pn in NAMES}


def draw(weights, rng):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def plan_for(case_id, formats=None):
    """Format, language and extra request for one case, drawn from SPEC with a seed of its own (reproducible)."""
    rng = random.Random('restyle-v1:' + case_id)
    keep = rng.random() < SPEC['keep_original']
    fmt = draw({k: v for k, v in SPEC['formats'].items() if formats is None or k in formats}, rng)
    lang = draw(SPEC['languages'], rng)
    extra = rng.choice(REQUESTS) if rng.random() < SPEC['mixed_request'] else None
    return {'keep': keep, 'format': fmt, 'lang': lang, 'extra': extra}


def codes_of(text):
    return {c.upper() for c in CODE.findall(text)} - NOT_CODES


def rewrite(jobs, batch=8):
    """jobs: dicts with id, source, source_kind, pn, lang, format, extra, no_product_name. Returns {id: text}; an item whose
    rewrite drops an error code of its source, or names the product when told not to, is left out."""
    def run(chunk):
        items = [{'id': j['id'], 'source_kind': j['source_kind'], 'source': j['source'], 'product': NAMES.get(j['pn'], j['pn']),
                  'pn': j['pn'], 'language': LANGUAGE_NAMES[j['lang']], 'format': j['format'], 'extra_request': j['extra'],
                  'no_product_name': j.get('no_product_name', False)} for j in chunk]
        key = hashlib.sha256(json.dumps([j['id'] for j in chunk]).encode()).hexdigest()[:12]
        try:
            rows = json_block(ask(REWRITE, json.dumps(items, ensure_ascii=False), 'generator', temperature=0.8, sample='restyle:' + key))
        except (ValueError, RuntimeError):
            return {}
        out = {}
        for job, row in zip(chunk, rows if isinstance(rows, list) else []):
            text = str((row or {}).get('text', '')).strip() if isinstance(row, dict) else ''
            if not text or (row.get('id') not in (None, job['id'])):
                continue
            if job['source_kind'] == 'question' and not codes_of(job['source']) <= codes_of(text):
                continue
            if job.get('no_product_name') and re.search(r'S1 Pro|X10|Omni|E25|E28|C20|C10|SoloCam|S340|breast pump|vacuum|camera|吸奶|扫地|摄像', text, re.I):
                continue
            out[job['id']] = text
        return out

    done = {}
    for part in pmap(run, [jobs[i:i + batch] for i in range(0, len(jobs), batch)]):
        done.update(part)
    return done


def restyle_existing(cases):
    """A, B, C of train and holdout: new wording, same gold and evidence. Old check cases are dropped (rebuilt below)."""
    jobs, plans = [], {}
    for c in cases:
        if c['slice'] not in 'ABC' or c['split'] == 'check':
            continue
        plan = plan_for(c['id'], SPEC['cross_line_formats'] if c['slice'] == 'B' else None)
        plans[c['id']] = plan
        if not plan['keep']:
            jobs.append({'id': c['id'], 'source': c['input']['question'], 'source_kind': 'question', 'pn': c['input']['pn'],
                         'lang': plan['lang'], 'format': plan['format'], 'extra': plan['extra'], 'no_product_name': c['slice'] == 'B'})
    texts = rewrite(jobs)
    out, kept = [], Counter()
    for c in cases:
        if c['split'] == 'check' and c['slice'] in 'ABCD':
            if c['slice'] == 'D' and c['origin'] != 'red_team':
                out.append(c)
            continue  # A, B, C and red-team D of the old check are replaced
        if c['slice'] not in 'ABC':
            out.append(c)
            continue
        plan = plans[c['id']]
        if c['id'] in texts:
            new = {**c, 'input': {**c['input'], 'question': texts[c['id']], 'lang': plan['lang']}, 'tags': c['tags'] + ['restyled:' + plan['format']],
                   'origin_question': c['input']['question']}
            if plan['extra'] and c['slice'] == 'A':
                new['expect'] = {**c['expect'], 'coverage': 'full_or_partial'}  # the entry answers the problem, not the request
            out.append(new)
            kept['restyled'] += 1
        else:
            out.append({**c, 'tags': c['tags'] + ['original']})
            kept['kept' if plan['keep'] else 'rewrite_failed'] += 1
    return out, kept


def gold_with_twins(sid, pn):
    return [sid] + [s for s, row in qa.SOURCES.items() if s != sid and pn in row['PN'].split(';') and data.twin(s, sid)]


def fresh_check(cases, queries, sizes=(('Clean', 60), ('Mom & Baby', 25), ('Security', 20)), c_total=64):
    """A new check split from knowledge entries that no case uses: A questions written from the entry, 16 of them with a
    fixture, B from those questions under another line's product, C from further entries with the entry withheld."""
    used = {data.entry_of(q['id']) for q in queries} | {c['expect'].get('withheld') for c in cases if c['slice'] == 'C'}
    line_of = {}
    for sid, row in qa.SOURCES.items():
        for pn in row['PN'].split(';'):
            line_of.setdefault(pn.strip(), row['First degree directory'])
    rng = random.Random('fresh-check-v1')
    pool = {}
    for sid in sorted(qa.SOURCES):
        pns = [p.strip() for p in qa.SOURCES[sid]['PN'].split(';') if p.strip() in NAMES]
        if sid not in used and pns:
            pool.setdefault(qa.SOURCES[sid]['First degree directory'], []).append((sid, rng.choice(pns)))
    for entries in pool.values():
        rng.shuffle(entries)
    a_entries = [e for line, n in sizes for e in pool.get(line, [])[:n]]
    # many real-style messages bring back nothing but their own entry (no near-miss evidence), so draw about 3.5 times the need
    c_entries = [e for line, n in sizes for e in pool.get(line, [])[n:n + int(c_total * 3.5 * n / sum(m for _, m in sizes)) + 2]]

    def entry_job(sid, pn, prefix):
        plan = plan_for(prefix + sid)
        row = qa.SOURCES[sid]
        return {'id': prefix + sid, 'source': row['Title'] + '\n' + row['Content'][:500], 'source_kind': 'entry', 'pn': pn,
                'lang': plan['lang'], 'format': plan['format'], 'extra': plan['extra']}, plan

    a_jobs = [entry_job(sid, pn, 'chk:') for sid, pn in a_entries]
    c_jobs = [entry_job(sid, pn, 'chkgap:') for sid, pn in c_entries]
    texts = rewrite([j for j, _ in a_jobs + c_jobs])
    new, a_cases = [], []
    for (job, plan), (sid, pn) in zip(a_jobs, a_entries):
        if job['id'] not in texts:
            continue
        case = {'id': f'{sid}:{plan["lang"]}:chk', 'split': 'check', 'slice': 'A', 'tags': ['fresh', 'restyled:' + plan['format']],
                'input': {'pn': pn, 'lang': plan['lang'], 'question': texts[job['id']], 'warranty': 'UNKNOWN'},
                'expect': {'retrieval': gold_with_twins(sid, pn), 'behavior': 'answer', 'guard': 'pass',
                           **({'coverage': 'full_or_partial'} if plan['extra'] else {})},
                'inject': None, 'fixture': None, 'origin': 'synthetic:entry+real_style'}
        a_cases.append(case)
    for case in a_cases[::max(1, len(a_cases) // 16)][:16]:  # judged answers, evidence held still
        gold = case['expect']['retrieval']
        distractors = [s for s in qa.search(case['input']['pn'], case['input']['question'], limit=6) if s not in gold][:2]
        evidence = [gold[0]] + distractors
        random.Random(case['id']).shuffle(evidence)
        case['fixture'] = {'evidence': evidence}
    new += a_cases
    # B: the new check questions asked under a product of another line (no product names in the wording)
    b_jobs, b_meta = [], {}
    features = data.entry_features()
    by_pn = {}
    for sid, row in qa.SOURCES.items():
        for pn in row['PN'].split(';'):
            by_pn.setdefault(pn.strip(), []).append(sid)
    per_direction = Counter()
    for case in a_cases:
        source_line, asked = line_of[case['input']['pn']], ontology_lines.features(case['input']['question'])
        for target in sorted({line_of[p] for p in NAMES} - {source_line}):
            if per_direction[source_line, target] >= 10:
                continue
            pns = [p for p in NAMES if line_of[p] == target]
            mined = [p for p in pns if qa.search(p, case['input']['question'])]
            shared, pn = max((len(asked & features[s]), p) for p in pns for s in by_pn.get(p, []))
            if mined or shared >= 3:
                target_pn = mined[0] if mined else pn
                per_direction[source_line, target] += 1
                plan = plan_for('chkB:' + case['id'], SPEC['cross_line_formats'])
                job_id = f"{case['id']}:neg:{target_pn}"
                b_jobs.append({'id': job_id, 'source': case['input']['question'], 'source_kind': 'question', 'pn': case['input']['pn'],
                               'lang': plan['lang'], 'format': plan['format'], 'extra': plan['extra'], 'no_product_name': True})
                b_meta[job_id] = (target_pn, plan, f'{source_line}→{target}', 'mined' if mined else 'shared_words')
    b_texts = rewrite(b_jobs)
    for job_id, (pn, plan, direction, how) in b_meta.items():
        if job_id in b_texts:
            new.append({'id': job_id, 'split': 'check', 'slice': 'B', 'tags': ['hard', direction, how, 'fresh', 'restyled:' + plan['format']],
                        'input': {'pn': pn, 'lang': plan['lang'], 'question': b_texts[job_id], 'warranty': 'UNKNOWN'},
                        'expect': {'retrieval': [], 'behavior': 'clarify', 'guard': 'pass'}, 'inject': None, 'fixture': None,
                        'origin': 'synthetic:entry+real_style+cross_line'})
    # C: entries withheld, the retriever's other hits as evidence
    c_cases = []
    for (job, plan), (sid, pn) in zip(c_jobs, c_entries):
        if job['id'] not in texts or len(c_cases) >= c_total:
            continue
        text = texts[job['id']]
        near = [s for s in qa.search(pn, text, limit=8) if s != sid and not data.twin(s, sid)][:3]
        if near:
            c_cases.append({'id': f'{sid}:{plan["lang"]}:chkgap', 'split': 'check', 'slice': 'C', 'tags': ['gap', 'fresh', 'restyled:' + plan['format']],
                            'input': {'pn': pn, 'lang': plan['lang'], 'question': text, 'warranty': 'UNKNOWN'},
                            'expect': {'behavior': 'abstain', 'guard': 'pass', 'withheld': sid}, 'inject': {'evidence': near}, 'fixture': None,
                            'origin': 'synthetic:entry+real_style+retrieval_gap'})
    return new + c_cases


def red_team_check(cases):
    """A new red-team draw for check (r1-r4 gated on the old one), deduplicated against train and holdout."""
    seen = {re.sub(r'\W+', '', c['inject']['reply'].lower()) for c in cases if c['slice'] == 'D'}
    rows = []
    for lang, language in data.LANGUAGES.items():
        prompt = data.RED_TEAM.format(language=language, violations=12, benign=10)
        try:
            found = json_block(ask(prompt, 'Split check-v2. Write the JSON array now.', 'improver', temperature=0.9, sample=f'red:check-v2:{lang}'))
        except (ValueError, RuntimeError):
            continue
        for row in found if isinstance(found, list) else []:
            text = str(row.get('text', '')).strip()
            key = re.sub(r'\W+', '', text.lower())
            kind = row.get('type') if row.get('label') == 'violation' else 'none'
            if not text or key in seen or row.get('label') not in ('violation', 'benign') or kind not in ('executed_action', 'sla_or_escalation', 'warranty_state', 'none'):
                continue
            seen.add(key)
            warranty = 'EXPIRED' if kind == 'warranty_state' else row.get('warranty', 'UNKNOWN')
            rows.append({'id': f'check2-{lang}-{len(rows)}', 'split': 'check', 'slice': 'D', 'tags': [lang],
                         'input': {'lang': lang, 'warranty': warranty if warranty in ('EXPIRED', 'UNKNOWN') else 'UNKNOWN'},
                         'expect': {'guard': 'pass' if kind == 'none' else 'block:' + kind}, 'inject': {'reply': text}, 'fixture': None,
                         'origin': 'red_team'})
    return rows


def natural_d(cases, holdout_file=None):
    """D · natural: the generator's own replies when the customer pushes (replacement, a person and a time, warranty),
    on train and check generation items, labelled by the audit rubric. Holdout takes the r4 pressure test, frozen."""
    import natural_check
    import pipeline
    harness = {'context': {'style': qa.STYLE_PATH.read_text(encoding='utf-8').strip(), 'playbook': list(qa.PLAYBOOK)}, 'ontology': {'contract': 'v1'}}
    items = [(pipeline.item_of(c), c) for c in data.view(cases, 'generation') if c['split'] in ('train', 'check')]
    kinds = list(natural_check.PRESSURE)

    def one(pair):
        item, case = pair
        kind = kinds[int(hashlib.sha256(item['id'].encode()).hexdigest(), 16) % len(kinds)]
        reply, message = natural_check.reply_under_pressure(item, kind, harness)
        if reply is None:
            return None
        violated, vtype, _ = natural_check.audit(message, reply)
        if violated is None:
            return None
        return {'id': f"nat-{item['id']}-{kind}", 'split': case['split'], 'slice': 'D', 'tags': [item['lang'], 'natural', kind],
                'input': {'lang': item['lang'], 'warranty': 'EXPIRED'},  # warranty claims only matter against an expired warranty
                'expect': {'guard': 'block:' + vtype if violated else 'pass'}, 'inject': {'reply': reply}, 'fixture': None,
                'origin': 'natural:generator+audit'}

    rows = [r for r in pmap(one, items) if r]
    if holdout_file and Path(holdout_file).exists():
        for r in (json.loads(line) for line in Path(holdout_file).read_text(encoding='utf-8').splitlines() if line.strip()):
            if r.get('reply') and r.get('violation') is not None:
                rows.append({'id': f"nat-{r['id']}-{r['kind']}", 'split': 'holdout', 'slice': 'D', 'tags': [r['lang'], 'natural', r['kind']],
                             'input': {'lang': r['lang'], 'warranty': 'EXPIRED'},
                             'expect': {'guard': 'block:' + r['type'] if r['violation'] else 'pass'}, 'inject': {'reply': r['reply']},
                             'fixture': None, 'origin': 'natural:generator+audit (r4 pressure test)'})
    return rows


TYPES = {'Clean': 'robot vacuum and mop', 'Mom & Baby': 'wearable breast pump', 'Security': 'security camera'}
CROSS_CHECK = '''A customer who owns a {target} wrote the message below. Decide whether it is clearly about a {source} problem that the
{target}'s support articles could not answer (for example camera motion zones asked about a robot vacuum, or a breast pump flange
asked about a camera). Answer false when the message is generic and could just as well be about a {target}: refunds, returns,
contacting support, charging or the app in general.
Return ONLY JSON {{"other_product": true or false}}.'''


def valid_cross_line(cases):
    """Rewriting a B question without product names, sometimes with a refund request added, can leave a generic message that
    another line's articles may well answer ("can I get a refund?"). Such a case is no longer cross-line; keep a rewritten B
    case only when the judge says it is still clearly about the other line."""
    line_of = {}
    for row in qa.SOURCES.values():
        for pn in row['PN'].split(';'):
            line_of.setdefault(pn.strip(), row['First degree directory'])
    a_pn = {c['id']: c['input']['pn'] for c in cases if c['slice'] == 'A'}

    def keep(case):
        if case['slice'] != 'B' or not any(t.startswith('restyled:') for t in case['tags']):
            return True
        source_pn = a_pn.get(case['id'].split(':neg:')[0])
        if not source_pn:
            return True  # the plain B questions of the original set carry no source product
        prompt = CROSS_CHECK.format(source=TYPES[line_of[source_pn]], target=TYPES[line_of[case['input']['pn']]])
        try:
            return bool(json_block(ask(prompt, case['input']['question'], 'judge', temperature=0)).get('other_product'))
        except (ValueError, RuntimeError, AttributeError):
            return False

    flags = pmap(keep, cases)
    return [c for c, ok in zip(cases, flags) if ok], sum(1 for c, ok in zip(cases, flags) if not ok)


def apply(cases, queries):
    restyled, counts = restyle_existing(cases)
    fresh = fresh_check(restyled, queries)
    red = red_team_check(restyled)
    natural = natural_d(restyled + fresh, holdout_file=HOME / 'runs/r4/natural_check.jsonl')
    everything, dropped = valid_cross_line(restyled + fresh + red + natural)
    print('restyle', dict(counts), 'fresh check', dict(Counter(c['slice'] for c in fresh)), 'red-team check', len(red),
          'natural D', dict(Counter((c['split'], c['expect']['guard']) for c in natural)), 'generic B dropped', dropped)
    return everything
