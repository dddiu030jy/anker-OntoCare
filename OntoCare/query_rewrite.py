"""Query rewriting before retrieval: one customer message → one short English problem statement.

Real customer email is long and noisy (greetings, order numbers, form templates, other products mentioned in passing) and
often not in English, while the knowledge base is English. On the 50 real emails the retriever found the answer for only
about 40% of free-text messages. The rewrite keeps only the problem, in English, and searches with it.

Safeguards:
- error codes and model numbers in the message must survive the rewrite; missing ones are appended, never invented
- no product name is given to the model, so the product-line check judges the customer's own words
- an empty, overlong or failed rewrite is dropped and the original message is searched alone
- the original message is always searched too and the two rankings are fused (reciprocal rank fusion): an entry both
  queries find rises, and each query keeps a place in the top three
- in the service it is off unless ONTOCARE_QUERY_REWRITE=1
"""
import json
import re

PROMPT = '''You turn one customer message to after-sales support into a short English search query for the product knowledge base.
- Keep only the problem: what the device does or fails to do, any error code, the device message, and what the customer already tried.
- Copy error codes and model numbers exactly as written. Do not add codes, models, causes or product types the customer did not mention.
- Drop greetings, order and serial numbers, dates, form labels, links, emotions, and requests for refunds, replacements or a person.
- Write in English, one or two short sentences, at most 40 words.
Return ONLY JSON {"query": "..."}.'''
CODE = re.compile(r'(?<![A-Za-z0-9])(E[B0-9][A-Z0-9]{0,3}|\d{4}|T\d{4}[A-Z0-9]?)(?![A-Za-z0-9])')
NOT_CODES = {'E25', 'E28', 'E20', 'E10'}
MAX_WORDS = 60


def codes(text):
    text = re.sub(r'\d{4}-\d{1,2}-\d{1,2}(?:T[\d:.+-]+)?', ' ', text)  # dates in form headers are not codes
    return [c for c in dict.fromkeys(m.upper() for m in CODE.findall(text)) if c not in NOT_CODES]


def repair(original, raw):
    """The usable rewrite, or None. Codes of the original that the rewrite lost are appended."""
    try:
        query = json.loads(raw).get('query') if raw and raw.strip().startswith('{') else raw
    except ValueError:
        query = raw
    query = ' '.join(str(query or '').split())
    if not query or len(query.split()) > MAX_WORDS:
        return None
    missing = [c for c in codes(original) if c not in query.upper()]
    return (query + ' ' + ' '.join(missing)).strip() if missing else query


def rewrite(text, complete):
    """complete(system, user) -> raw model text or None (the caller's model client)."""
    try:
        return repair(text, complete(PROMPT, text))
    except Exception:  # a failed rewrite must never break retrieval
        return None


def fuse(first, second, limit=3, k=60):
    """Reciprocal rank fusion of two rankings; on a tie the first ranking wins."""
    score = {}
    for weight_order, ranking in enumerate((first, second)):
        for rank, ident in enumerate(ranking):
            score[ident] = score.get(ident, 0.0) + 1.0 / (k + rank + 1) + (1e-9 if weight_order == 0 else 0.0)
    return sorted(score, key=lambda s: -score[s])[:limit]
