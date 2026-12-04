"""Reranking after retrieval: the lexical retriever proposes candidates, the model picks the entries that answer the message.

Why: on the 50 real emails the lexical retriever put the answer in its top 3 for 34 of 45, but the answer was among its
top 20 candidates (no score floor) for 40. The misses were a ranking and cut-off problem, not a recall problem: customers
describe symptoms, entries are titled by the fix, and a word-overlap score cannot tell which candidate addresses the
symptom. A language model can, so the work is split:
  recall    retrieval_algorithm.candidates(): up to K entries of the product, best first, no score floor, for the message
            and for its query rewrite, fused by reciprocal rank
  decide    one model call reads the message and the numbered candidates (title + start of the content) and returns at
            most 3 of them, best first, or none

Safeguards:
- the product-line check runs before, as without reranking; candidates are only entries of the customer's product
- the model answers with candidate numbers, so it cannot cite an entry that was not retrieved
- a failed or unreadable call falls back to the lexical top 3, so reranking never loses an answer to an outage
- the evolution loop (evolution/rsi, component 重排) may change INSTRUCTIONS, K and the snippet length; the answer format,
  the candidate rendering and the fallback stay fixed
- in the service it is off unless ONTOCARE_RERANK=1; agents/rerank.json, when present, holds a promoted setting
"""
import json
import re
from pathlib import Path

import query_rewrite

INSTRUCTIONS = '''You choose the support articles that answer a customer's message to after-sales support for one product.
You get the customer's message, a short English summary of the problem (may be missing), and numbered candidate articles of
that product, each with its title and the start of its content. Customers describe what they see, not the fix, and articles
are often titled by the fix, so judge by what each article is about, not by shared words.
- Pick the articles that address the customer's actual problem: the same symptom, part, error code or app message, and the
  same situation (setup, use, cleaning, charging, connection).
- An error code or device message the customer quotes is decisive: an article for another code is wrong even if the topic is close.
- If the message raises several problems, cover the main one first, then the others.
- A refund, replacement, warranty or contact request is not a product problem; pick articles for the device problem behind it.
- Pick at most 3, best first; fewer is better than adding weak matches. Pick none only when no candidate is about the problem.'''
FORMAT = '''Return ONLY JSON {"why": "one short sentence", "ids": [candidate numbers, best first]}.'''
SETTINGS = {'instructions': INSTRUCTIONS, 'k': 20, 'snippet': 300}
MESSAGE_CHARS = 1500
PROMOTED = Path(__file__).resolve().parent / 'agents' / 'rerank.json'


def settings():
    """The promoted setting when there is one, else the hand-written start."""
    if PROMOTED.exists():
        try:
            return {**SETTINGS, **json.loads(PROMOTED.read_text(encoding='utf-8'))}
        except ValueError:
            pass
    return dict(SETTINGS)


def pool(retriever, pn, text, sources, k, rewritten=None):
    """Recall stage: the candidates of the message and of its rewrite, fused by reciprocal rank."""
    first = retriever.candidates(pn, text, sources, k)
    if not rewritten:
        return first
    return query_rewrite.fuse(retriever.candidates(pn, rewritten, sources, k), first, k)


def clean(text, limit):
    text = re.sub(r'https?://\S+', '[link]', str(text or ''))
    text = ' '.join(text.split())
    return text[:limit] + ('…' if len(text) > limit else '')


def prompt(setting):
    return setting['instructions'].strip() + '\n' + FORMAT


def message(text, rewritten, ids, sources, snippet):
    lines = [f'Customer message: {clean(text, MESSAGE_CHARS)}', f"Problem summary: {rewritten or '(none)'}", '', 'Candidates:']
    for number, sid in enumerate(ids, 1):
        row = sources[sid]
        body = clean(row.get('Content', ''), snippet) if snippet else ''
        lines.append(f"[{number}] {clean(row.get('Title', ''), 200)}" + (f' :: {body}' if body else ''))
    return '\n'.join(lines)


def parse(raw, ids, limit=3):
    """The chosen entry ids, or None when the reply is unreadable. Numbers outside the list are ignored."""
    text = (raw or '').strip()
    fenced = re.search(r'```(?:json)?\s*(.*?)```', text, re.S)
    text = fenced.group(1) if fenced else text
    found = re.search(r'\{.*\}', text, re.S)
    try:
        picked = json.loads(found.group(0) if found else text).get('ids')
    except (ValueError, AttributeError):
        return None
    if not isinstance(picked, list):
        return None
    out = []
    for number in picked:
        if isinstance(number, str) and number.strip().isdigit():
            number = int(number.strip())
        if isinstance(number, int) and not isinstance(number, bool) and 1 <= number <= len(ids) and ids[number - 1] not in out:
            out.append(ids[number - 1])
    return out[:limit]


def rerank(text, rewritten, ids, sources, complete, setting=None):
    """complete(system, user) -> raw model text. Returns the chosen ids (possibly empty), or None when the call failed."""
    setting = setting or settings()
    if not ids:
        return []
    try:
        return parse(complete(prompt(setting), message(text, rewritten, ids, sources, setting['snippet'])), ids)
    except Exception:  # a failed call must never break retrieval; the caller falls back to the lexical top 3
        return None
