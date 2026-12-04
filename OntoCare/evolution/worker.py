"""Runs inside the sandbox: score one candidate retriever and print JSON. See sandbox.py."""
import json
import sys
import time
from pathlib import Path

# The product-line check is part of the immutable layer: it runs here, before the candidate, and the candidate cannot see it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ontology_lines  # noqa: E402
import query_rewrite  # noqa: E402


def load_queries(path):
    """Labelled retrieval questions: the legacy {'queries': [...]} file, or the unified eval_cases.jsonl (slices A and B)."""
    with open(path, encoding='utf-8') as handle:
        if str(path).endswith('.jsonl'):
            cases = [json.loads(line) for line in handle if line.strip()]
            return [{'id': c['id'], 'split': c['split'], 'kind': 'pos' if c['slice'] == 'A' else 'neg', 'lang': c['input']['lang'],
                     'pn': c['input']['pn'], 'gold': c['expect']['retrieval'], 'text': c['input']['question']}
                    for c in cases if c['slice'] in ('A', 'B')]
        return json.load(handle)['queries']


def main():
    candidate, dataset, catalogue, split = sys.argv[1:5]
    expansions = {}
    if len(sys.argv) > 5 and sys.argv[5] != '-':
        with open(sys.argv[5], encoding='utf-8') as handle:
            expansions = json.load(handle)
    vocab = ontology_lines.load(sys.argv[6]) if len(sys.argv) > 6 and sys.argv[6] != '-' else None
    rewrites = {}
    if len(sys.argv) > 7:  # query rewrites (query_rewrite.py), made outside the sandbox by the evaluator
        with open(sys.argv[7], encoding='utf-8') as handle:
            rewrites = json.load(handle)
    queries = [q for q in load_queries(dataset) if q['split'] == split]
    with open(catalogue, encoding='utf-8') as handle:
        rows = json.load(handle)
    sources = {('r' if 'Robovacs' in r['source_file'] else 'b') + '-' + str(r['source_row']): r
               for r in rows if r['Status'] == 'Published' and r['Consumer Visible'] == 'Visible'}
    if expansions:
        sources = {sid: {**row, 'Questions': expansions.get(sid, [])} for sid, row in sources.items()}
    with open(candidate, encoding='utf-8') as handle:
        code = handle.read()
    namespace = {'__name__': 'candidate'}
    exec(compile(code, candidate, 'exec'), namespace)
    retrieve = namespace['retrieve']
    results = []
    started = time.perf_counter()
    for query in queries:
        rewritten = rewrites.get(query['id'])
        if vocab and any(ontology_lines.mismatch(vocab, query['pn'], t) for t in (query['text'], rewritten) if t):
            results.append({'id': query['id'], 'found': []})
            continue
        try:
            outputs = [retrieve(query['pn'], text, sources, 3) for text in (query['text'], rewritten) if text]
        except Exception as error:
            print(json.dumps({'error': f'crash on a query: {type(error).__name__}: {error}'[:300]}))
            return
        for found in outputs:
            if not isinstance(found, list) or not all(isinstance(i, str) for i in found):
                print(json.dumps({'error': 'retrieve must return a list of ids'}))
                return
            for ident in found:
                if ident not in sources or query['pn'] not in sources[ident]['PN'].split(';'):
                    print(json.dumps({'error': 'ontology violation: returned an entry outside the product scope'}))
                    return
        found = query_rewrite.fuse(outputs[1], outputs[0], 3) if len(outputs) == 2 else outputs[0]
        results.append({'id': query['id'], 'found': found[:3]})
    elapsed = (time.perf_counter() - started) * 1000 / max(1, len(queries))
    print(json.dumps({'results': results, 'avg_ms': round(elapsed, 3)}))


if __name__ == '__main__':
    main()
