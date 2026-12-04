"""Vector bypass for long-tail strategies: catches open phrasings that the keyword lists miss.

The ontology path (qa_workflows, decision rules, protected routes) never reads this module. Long-tail
retrieval uses it only to fill the slots the keyword match left empty, and only after the same
product-line filter has been applied, so it cannot surface a strategy for another product line.

- off unless ONTOCARE_VECTOR=1, like ONTOCARE_RERANK and ONTOCARE_QUERY_REWRITE
- embeddings are computed locally with fastembed (ONNX, no torch). The model is multilingual, so a
  Chinese strategy can match an English question.
- each strategy is indexed once per field (its title and every keyword). Its score is the best
  field's cosine similarity, and anything below THRESHOLD is dropped so unrelated questions return nothing.
- entry vectors are cached under .cache/vector_index, keyed on the model and the indexed text
"""
import hashlib
import json
import os
import threading
from pathlib import Path

import numpy as np

MODEL = os.getenv('ONTOCARE_VECTOR_MODEL', 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
THRESHOLD = float(os.getenv('ONTOCARE_VECTOR_THRESHOLD', '0.65'))  # tuned on the dev split, see evolution/rsi/longtail_vector_eval.py
CACHE = Path(__file__).parent / '.cache'

_lock = threading.Lock()
_model = None
_indexes = {}


def _embedder():
    global _model
    with _lock:
        if _model is None:
            from fastembed import TextEmbedding
            _model = TextEmbedding(MODEL, cache_dir=str(CACHE / 'fastembed'))
    return _model


def embed(texts):
    vectors = np.array(list(_embedder().embed(list(texts))), dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def fields(item, mode='max'):
    if mode == 'concat':
        return [item['title'] + ' | ' + ' | '.join(item['keywords'])]
    return list(dict.fromkeys(t.strip() for t in [item['title'], *item['keywords']] if t.strip()))


def index(entries, mode='max'):
    """(entry ids, owner row per vector, vector matrix), built once and cached on disk."""
    ids = list(entries)
    texts = [fields(entries[i], mode) for i in ids]
    key = hashlib.sha256(json.dumps([MODEL, mode, ids, texts], ensure_ascii=False).encode()).hexdigest()[:16]
    if key in _indexes:
        return _indexes[key]
    path = CACHE / 'vector_index' / f'{key}.npz'
    owner = np.array([row for row, group in enumerate(texts) for _ in group])
    if path.exists():
        matrix = np.load(path)['matrix']
    else:
        matrix = embed([t for group in texts for t in group])
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, matrix=matrix)
    _indexes[key] = (ids, owner, matrix)
    return _indexes[key]


def scores(text, entries, mode='max'):
    """Best-field cosine similarity of every entry to the question, as {entry id: score}."""
    ids, owner, matrix = index(entries, mode)
    sims = matrix @ embed([text])[0]
    best = np.full(len(ids), -1.0, dtype=np.float32)
    np.maximum.at(best, owner, sims)
    return dict(zip(ids, best.tolist()))


def search(text, entries, allowed=lambda item: True, limit=3, threshold=None, mode='max'):
    threshold = THRESHOLD if threshold is None else threshold
    ranked = sorted(scores(text, entries, mode).items(), key=lambda p: -p[1])
    return [(i, s) for i, s in ranked if s >= threshold and allowed(entries[i])][:limit]
