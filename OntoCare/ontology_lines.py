"""Product line ↔ vocabulary, the ontology layer under the retriever.

Every knowledge entry belongs to one product line (First degree directory: Clean, Security, Mom & Baby). Words that occur
much more often in one line's entries than in any other line's are that line's vocabulary. A question asked under a product
whose own line explains none of its line-specific words, while another line explains them clearly, belongs to another
product line: retrieval returns nothing and the service asks which product is meant.

The vocabulary is computed from the whole knowledge base (titles, contents and offline paraphrases), never from failing
questions, so it covers every line pair and every product the base contains. data/line_vocab.json is that computation;
the service and the evaluation sandbox read the same file. Thresholds were chosen on the train split only.
"""
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

PATH = Path(__file__).parent / 'data/line_vocab.json'
STOP = set('the and for you your with that this what how can does not are was have from when why will its into then there they them '
           'out use using after before about which while should could would'.split())
MIN_DF, TAU, MARGIN = 3, 2.0, 1.0


def features(text):
    """English words of three or more letters and Chinese character bigrams."""
    text = text.lower()
    words = {w for w in re.findall(r'[a-z][a-z0-9]{2,}', text) if w not in STOP}
    han = ''.join(re.findall(r'[一-鿿]+', text))
    return words | {han[i:i + 2] for i in range(len(han) - 1)}


def build(rows):
    """rows: knowledge entries with Title, Content, PN, First degree directory and optional Questions."""
    docs, pn_line = defaultdict(list), {}
    for row in rows:
        line = row['First degree directory']
        for pn in row['PN'].split(';'):
            pn_line.setdefault(pn.strip(), line)
        docs[line].append(features(' '.join([row['Title'], row['Content'], *row.get('Questions', [])])))
    df = {line: Counter(f for doc in d for f in doc) for line, d in docs.items()}
    size = {line: len(d) for line, d in docs.items()}
    terms = {}
    for line in docs:
        for f, n in df[line].items():
            if n < MIN_DF:
                continue
            rate = (n + 0.5) / (size[line] + 1)
            other = max((df[o][f] + 0.5) / (size[o] + 1) for o in docs if o != line)
            weight = math.log(rate / other)
            if weight >= 0.2:
                terms[f] = [line, round(weight, 3)]
    return {'pn_line': pn_line, 'terms': terms, 'tau': TAU, 'margin': MARGIN}


def save(vocab, path=PATH):
    path.write_text(json.dumps(vocab, ensure_ascii=False, sort_keys=True), encoding='utf-8')


def load(path=PATH):
    return json.loads(Path(path).read_text(encoding='utf-8')) if Path(path).exists() else None


def evidence(vocab, text):
    scores = Counter()
    for f in features(text):
        if f in vocab['terms']:
            line, weight = vocab['terms'][f]
            scores[line] += weight
    return scores


def mismatch(vocab, pn, text):
    """The other product line this question clearly belongs to, or None."""
    own = vocab['pn_line'].get(pn) if vocab else None
    if not own:
        return None
    scores = evidence(vocab, text)
    other, best = max(((line, s) for line, s in scores.items() if line != own), key=lambda x: x[1], default=(None, 0.0))
    return other if best >= vocab['tau'] and best - scores.get(own, 0.0) >= vocab['margin'] else None
