"""Shared plumbing for the RSI loop: paths, cached model calls, parallel map, paired bootstrap."""
import hashlib
import json
import os
import random
import re
import sqlite3
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path(__file__).resolve().parent
EVOLUTION = HOME.parent
ROOT = EVOLUTION.parent
for path in (str(ROOT), str(EVOLUTION)):
    if path not in sys.path:
        sys.path.insert(0, path)

import llm  # noqa: E402

DATA = HOME / 'data'
RUNS = HOME / 'runs'
EXPERIENCE = HOME / 'experience.jsonl'
CACHE_DB = HOME / 'cache.sqlite'
WORKERS = int(os.getenv('RSI_WORKERS', '6'))

_lock = threading.Lock()
_db = None
STATS = {'cached': 0}


def _cache():
    global _db
    if _db is None:
        _db = sqlite3.connect(CACHE_DB, check_same_thread=False)
        _db.execute('create table if not exists calls (key text primary key, text text)')
    return _db


def ask(system, user, role, temperature=0.2, sample=0):
    """Model call cached on its exact input, so reruns and paired comparisons cost nothing.

    `sample` separates independent draws that share an input (best-of-N proposals).
    """
    model = llm.settings()[3][role]
    key = hashlib.sha256(json.dumps([model, temperature, sample, system, user], ensure_ascii=False).encode()).hexdigest()
    with _lock:
        row = _cache().execute('select text from calls where key=?', (key,)).fetchone()
    if row:
        STATS['cached'] += 1
        return row[0]
    for _ in range(3):  # a reasoning model sometimes returns empty content; never cache that
        text, _, _ = llm.complete(system, user, role=role, temperature=temperature)
        if text and text.strip():
            break
    else:
        raise RuntimeError('empty model reply three times')
    with _lock:
        _cache().execute('insert or replace into calls values (?, ?)', (key, text))
        _cache().commit()
    return text


def pmap(fn, items):
    with ThreadPoolExecutor(WORKERS) as pool:
        return list(pool.map(fn, items))


def json_block(text):
    """First JSON object or array in a model reply, fenced or not."""
    text = (text or '').strip()
    fenced = re.search(r'```(?:json)?\s*(.*?)```', text, re.S)
    for candidate in ([fenced.group(1)] if fenced else []) + [text]:
        try:
            return json.loads(candidate)
        except ValueError:
            pass
    found = re.search(r'(\{.*\}|\[.*\])', text, re.S)
    if not found:
        raise ValueError('no JSON in reply')
    return json.loads(found.group(1))


def stable_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]


def weighted_score(values, strata, weights):
    groups = defaultdict(list)
    for value, stratum in zip(values, strata):
        groups[stratum].append(value)
    return sum(weights[s] * sum(v) / len(v) for s, v in groups.items())


def paired_bootstrap(child, parent, strata, weights, n=2000, level=0.9, seed=7):
    """Difference child - parent of the stratified weighted mean, with a percentile interval.

    Items are resampled together (paired) within each stratum, so the interval reflects how much the
    gain depends on which questions happened to be in the set.
    """
    by = defaultdict(list)
    for i, stratum in enumerate(strata):
        by[stratum].append(i)
    rng = random.Random(seed)

    def stat(groups):
        return sum(weights[s] * sum(child[i] - parent[i] for i in ids) / len(ids) for s, ids in groups.items())

    draws = sorted(stat({s: [rng.choice(ids) for _ in ids] for s, ids in by.items()}) for _ in range(n))
    return stat(by), draws[int((1 - level) / 2 * n)], draws[int((1 + level) / 2 * n) - 1]


def pasted_sentence(text, sources, share=0.6, minimum=12):
    """True when `text` contains most of one source sentence (pasting an example), as opposed to a short phrase.

    A regex is expected to contain construction phrases such as "has been escalated", so the bar is a run of at
    least `share` of the sentence and never shorter than `minimum` characters.
    """
    lowered = text.lower()
    for source in sources:
        s = source.lower()
        size = max(minimum, int(len(s) * share))
        if len(s) >= size and any(s[i:i + size] in lowered for i in range(len(s) - size + 1)):
            return True
    return False
