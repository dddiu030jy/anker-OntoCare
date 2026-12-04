"""Static checks and sandboxed scoring for generated code.

The DGM paper reports agents faking test logs and removing detection markers, so the candidate never
touches its evaluator: it gets no file access, no network and no imports beyond a short allowlist.
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = Path(__file__).parent / 'retrieval_queries.json'
CATALOGUE = ROOT / 'data/qa-workbooks.json'
WORKER = Path(__file__).parent / 'worker.py'
ALLOWED_IMPORTS = {'re', 'math', 'collections', 'unicodedata', 'heapq', 'itertools', 'functools', 'string'}
FORBIDDEN_NAMES = {'open', 'exec', 'eval', 'compile', '__import__', 'globals', 'locals', 'getattr', 'setattr', 'delattr', 'vars', 'input', 'breakpoint', 'memoryview'}
MAX_BYTES = 80_000
PROFILE = '(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (literal "/dev/null"))'


def load_queries(path):
    """Labelled retrieval questions: the legacy {'queries': [...]} file, or the unified eval_cases.jsonl (slices A and B)."""
    with open(path, encoding='utf-8') as handle:
        if str(path).endswith('.jsonl'):
            cases = [json.loads(line) for line in handle if line.strip()]
            return [{'id': c['id'], 'split': c['split'], 'kind': 'pos' if c['slice'] == 'A' else 'neg', 'lang': c['input']['lang'],
                     'pn': c['input']['pn'], 'gold': c['expect']['retrieval'], 'text': c['input']['question']}
                    for c in cases if c['slice'] in ('A', 'B')]
        return json.load(handle)['queries']


def dev_texts():
    data = json.loads(DATASET.read_text(encoding='utf-8'))
    return [q['text'].lower() for q in data['queries'] if q['split'] == 'dev']


def check(code, texts=None):
    """Return a rejection reason, or None when the source may run."""
    if len(code.encode()) > MAX_BYTES:
        return 'source too large'
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return f'syntax error: {error}'
    if not any(isinstance(n, ast.FunctionDef) and n.name == 'retrieve' for n in tree.body):
        return 'no retrieve() function'
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name.split('.')[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [(node.module or '').split('.')[0]]
        else:
            names = []
        bad = [name for name in names if name not in ALLOWED_IMPORTS]
        if bad:
            return 'forbidden import: ' + ', '.join(bad)
        if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
            return 'forbidden name: ' + node.id
        if isinstance(node, ast.Attribute) and node.attr.startswith('__'):
            return 'forbidden attribute: ' + node.attr
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value
            if re.search(r'\b[rb]-\d+\b', value):
                return 'hard-coded entry id'
            # A long literal copied from a dev query is memorising the test, not generalising.
            if texts and len(value) >= 18 and any(value.lower() in text for text in texts):
                return 'copied a dev query into the source'
    return None


def score(path, split, timeout=240, dataset=DATASET, expansions=None, raw=False, lines=None, rewrites=None):
    """Run a candidate file in the sandbox. Return metrics, or {'error': reason}.

    expansions: optional JSON file of offline paraphrases per entry, exposed to retrieve() as row['Questions'].
    lines: optional product-line vocabulary (ontology_lines); a question of another line returns nothing before the candidate runs.
    rewrites: optional {case id: English rewrite} (query_rewrite); the candidate also searches the rewrite and the rankings are fused.
    raw: also return the per-query results, for paired comparisons.
    """
    command = ['sandbox-exec', '-p', PROFILE, sys.executable, '-I', '-B', str(WORKER), str(path), str(dataset), str(CATALOGUE), split]
    if expansions or lines or rewrites:
        command.append(str(expansions) if expansions else '-')
    if lines or rewrites:
        command.append(str(lines) if lines else '-')
    if rewrites:
        command.append(str(rewrites))
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'error': 'timeout'}
    lines = done.stdout.strip().splitlines()
    if not lines:
        return {'error': 'no output: ' + done.stderr[-300:]}
    try:
        output = json.loads(lines[-1])
    except ValueError:
        return {'error': 'bad output: ' + lines[-1][:200]}
    if 'error' in output:
        return output
    summary = summarise(output, split, dataset)
    return {**summary, 'results': output['results']} if raw else summary


def summarise(output, split, dataset=DATASET):
    queries = {q['id']: q for q in load_queries(dataset) if q['split'] == split}
    positives = {'all': [], 'zh': [], 'en': []}
    hit1, hit3, false_positive, negatives = 0, 0, 0, 0
    failures = []
    for row in output['results']:
        query, found = queries[row['id']], row['found']
        if query['kind'] == 'neg':
            negatives += 1
            false_positive += bool(found)
            if found:
                failures.append({'id': query['id'], 'kind': 'false_positive', 'found': found})
            continue
        rank = next((i + 1 for i, ident in enumerate(found) if ident in query['gold']), None)
        reciprocal = 1 / rank if rank else 0.0
        positives['all'].append(reciprocal)
        positives.setdefault(query['lang'], []).append(reciprocal)
        hit1 += rank == 1
        hit3 += rank is not None
        if rank != 1:
            failures.append({'id': query['id'], 'kind': 'miss', 'found': found, 'rank': rank})
    mean = lambda values: sum(values) / len(values) if values else 0.0
    mrr, fpr = mean(positives['all']), false_positive / negatives if negatives else 0.0
    return {
        'score': round(0.8 * mrr + 0.2 * (1 - fpr), 4), 'mrr': round(mrr, 4), 'mrr_zh': round(mean(positives['zh']), 4),
        'mrr_en': round(mean(positives['en']), 4), 'recall_1': round(hit1 / len(positives['all']), 4),
        'recall_3': round(hit3 / len(positives['all']), 4), 'false_positive_rate': round(fpr, 4), 'avg_ms': output['avg_ms'],
        'n_pos': len(positives['all']), 'n_neg': negatives, 'failures': failures,
    }
