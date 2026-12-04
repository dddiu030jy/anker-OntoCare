#!/usr/bin/env python3
"""Retrieval questions written from the customer's side, for train and check (step 0 of the retrieval plan).

Why: the v2 check split was written from the entry and copies its wording: 0.70 of the answer title's words appear in the
question and 29% copy the whole title, against 0.49 and 9% for the real emails. The current retriever finds 89% of it
against 76% of the real emails, so a retrieval change cannot show its gain there. These questions describe what the
customer experiences, not the fix, and are chosen so that their overlap with the answer's title follows the real emails'
distribution (four bins, an aggregate statistic counted once and frozen; no real sentence is shown to the model).

Entries come from the train and check splits only, never holdout, so the split by entry holds. Per entry the model writes
three messages (vague / everyday / specific); train keeps two per entry, check one. The new cases are slice A without a
fixture: only the retrieval views (检索, 重排) read them.

  .venv/bin/python evolution/rsi/symptom.py      adds them to data/eval_cases.jsonl (the previous file goes to data/legacy)
"""
import hashlib
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ask, json_block, pmap  # noqa: E402
import data  # noqa: E402
import restyle  # noqa: E402

import qa_workflows as qa  # noqa: E402
import retrieval_algorithm as ra  # noqa: E402

REAL_BINS = (0.29, 0.18, 0.24, 0.29)  # share of real emails whose question holds <25%, 25-50%, 50-75%, >=75% of the answer title's words
EDGES = (0.25, 0.5, 0.75)
PER_ENTRY = {'train': 2, 'check': 1}
VARIANTS = ('vague', 'everyday', 'specific')
PROMPT = '''You write the messages real customers send to Anker/eufy after-sales support about the problem one support article solves.
The customer has NOT read the article: they describe what they see, hear or experience in everyday words, sometimes with a guess
at the cause or what they already tried. They do not know the fix, the article's terms or its title.
For each item write three different messages about the same problem:
- "vague": only the symptom as the customer experiences it, no technical terms; the reader must infer which part or function is meant.
- "everyday": the symptom with context (when it happens, how long, what they tried), in the customer's own words.
- "specific": a customer who looked closely: names the part, or quotes the app message or error code exactly as the article has it.
Rules:
- The same article must still be the right answer: keep its problem, add no other problem.
- Do not reuse the title's wording where a customer would naturally say it differently; never copy the article's sentences.
- If the article is about an error code, "everyday" and "specific" quote that code (customers copy it from the app).
- extra_request, when given: also make that request naturally in each message.
- Write in the given language and format. Typical length: {length}; a short format is one line.
Formats:
{formats}
Return ONLY a JSON array of {{"id": "...", "vague": "...", "everyday": "...", "specific": "..."}}, one per item, in order.'''.format(
    length=restyle.SPEC['length'], formats='\n'.join(f'- {k}: {v}' for k, v in restyle.FORMATS.items()))


def overlap(text, sid):
    """Share of the answer title's words (after the retriever's own normalisation) that the question contains."""
    title = ra.terms(qa.SOURCES[sid]['Title'])
    return len(title & ra.terms(text)) / max(1, len(title))


def bin_of(value):
    return sum(value >= edge for edge in EDGES)


def entries(cases):
    """(split, entry, product) for every A entry of train and check."""
    seen = {}
    for c in cases:
        if c['slice'] == 'A' and c['split'] in PER_ENTRY and 'symptom' not in c['origin']:
            sid = c['expect']['retrieval'][0]
            seen.setdefault((c['split'], sid), c['input']['pn'])
    return [(split, sid, pn) for (split, sid), pn in sorted(seen.items())]


def write(jobs, batch=6):
    """jobs: (split, sid, pn, plan). Returns {sid: {variant: text}}; a variant that drops the title's error code is left out
    (vague may omit it)."""
    def run(chunk):
        items = [{'id': sid, 'product': restyle.NAMES.get(pn, pn), 'language': restyle.LANGUAGE_NAMES[plan['lang']], 'format': plan['format'],
                  'extra_request': plan['extra'], 'article_title': qa.SOURCES[sid]['Title'], 'article_content': qa.SOURCES[sid]['Content'][:700]}
                 for _, sid, pn, plan in chunk]
        key = hashlib.sha256(json.dumps([sid for _, sid, _, _ in chunk]).encode()).hexdigest()[:12]
        try:
            rows = json_block(ask(PROMPT, json.dumps(items, ensure_ascii=False), 'generator', temperature=0.8, sample='symptom-v1:' + key))
        except (ValueError, RuntimeError):
            return {}
        out = {}
        for (_, sid, _, _), row in zip(chunk, rows if isinstance(rows, list) else []):
            if not isinstance(row, dict) or row.get('id') not in (None, sid):
                continue
            codes = restyle.codes_of(qa.SOURCES[sid]['Title'])
            texts = {}
            for variant in VARIANTS:
                text = str(row.get(variant, '')).strip()
                if text and (variant == 'vague' or codes <= restyle.codes_of(text)):
                    texts[variant] = text
            out[sid] = texts
        return out

    written = {}
    for part in pmap(run, [jobs[i:i + batch] for i in range(0, len(jobs), batch)]):
        written.update(part)
    return written


def choose(options, per_entry):
    """options: {sid: {variant: text}}. Picks per_entry variants per entry so the overlap bins follow REAL_BINS: entries with
    the fewest choices first, each time the variant whose bin is furthest below its target."""
    total = sum(min(per_entry, len(v)) for v in options.values())
    target = [share * total for share in REAL_BINS]
    have = [0] * 4
    picked = {}
    for sid in sorted(options, key=lambda s: (len(options[s]), s)):
        left = dict(options[sid])
        picked[sid] = []
        for _ in range(min(per_entry, len(left))):
            variant = max(left, key=lambda v: (target[bin_of(overlap(left[v], sid))] - have[bin_of(overlap(left[v], sid))], v))
            have[bin_of(overlap(left[variant], sid))] += 1
            picked[sid].append((variant, left.pop(variant)))
    return picked


def build(cases):
    jobs = [(split, sid, pn, restyle.plan_for(f'symptom-v1:{split}:{sid}')) for split, sid, pn in entries(cases)]
    written = write(jobs)
    new = []
    for split in PER_ENTRY:
        mine = {sid: written[sid] for s, sid, _, _ in jobs if s == split and written.get(sid)}
        meta = {sid: (pn, plan) for s, sid, pn, plan in jobs if s == split}
        for sid, chosen in sorted(choose(mine, PER_ENTRY[split]).items()):
            pn, plan = meta[sid]
            for n, (variant, text) in enumerate(chosen, 1):
                new.append({'id': f'{sid}:sym{n}', 'split': split, 'slice': 'A', 'tags': ['symptom:' + variant, 'restyled:' + plan['format']],
                            'input': {'pn': pn, 'lang': plan['lang'], 'question': text, 'warranty': 'UNKNOWN'},
                            'expect': {'retrieval': restyle.gold_with_twins(sid, pn), 'behavior': 'answer', 'guard': 'pass',
                                       **({'coverage': 'full_or_partial'} if plan['extra'] else {})},
                            'inject': None, 'fixture': None, 'origin': 'synthetic:symptom'})
    return new


def main():
    cases = [c for c in data.load() if c['origin'] != 'synthetic:symptom']
    new = build(cases)
    data.LEGACY.mkdir(exist_ok=True)
    shutil.copy2(data.CASES, data.LEGACY / f"eval_cases_{hashlib.sha256(data.CASES.read_bytes()).hexdigest()[:8]}.jsonl")
    data.CASES.write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in cases + new), encoding='utf-8')
    data.ensure_rewrites([(c['id'], c['input']['question']) for c in new])
    for split in PER_ENTRY:
        mine = [c for c in new if c['split'] == split]
        bins = Counter(bin_of(overlap(c['input']['question'], c['expect']['retrieval'][0])) for c in mine)
        print(split, len(mine), 'overlap bins', [round(bins[b] / max(1, len(mine)), 2) for b in range(4)], 'real', list(REAL_BINS),
              'variants', dict(Counter(c['tags'][0] for c in mine)), 'languages', dict(Counter(c['input']['lang'] for c in mine)))


if __name__ == '__main__':
    main()
