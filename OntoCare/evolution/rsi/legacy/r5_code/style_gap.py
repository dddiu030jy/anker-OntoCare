#!/usr/bin/env python3
"""Classifier two-sample test (Lopez-Paz & Oquab, ICLR 2017): can a simple classifier tell synthetic customer messages from
the 50 real emails? Held-out accuracy near 50% means the two look alike; near 100% means they are easy to tell apart.

Naive Bayes on character trigrams, 50 real against 50 synthetic messages per draw, 5-fold cross-validation, 20 draws.
Reads only the inputs of the real emails, never their labels; run once per evaluation-set version.

  .venv/bin/python evolution/rsi/style_gap.py data/legacy/eval_cases_<old>.jsonl data/eval_cases.jsonl
"""
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent


def grams(text):
    text = ' '.join(text.lower().split())
    return Counter(text[i:i + 3] for i in range(len(text) - 2))


def train(rows):
    counts = {0: Counter(), 1: Counter()}
    for g, y in rows:
        counts[y].update(g)
    vocab = set(counts[0]) | set(counts[1])
    totals = {y: sum(c.values()) + len(vocab) for y, c in counts.items()}
    return lambda g: max((0, 1), key=lambda y: sum(n * math.log((counts[y][t] + 1) / totals[y]) for t, n in g.items()))


def accuracy(real, synthetic, draws=20, folds=5, seed=7):
    rng = random.Random(seed)
    scores = []
    for _ in range(draws):
        rows = [(grams(t), 1) for t in real] + [(grams(t), 0) for t in rng.sample(synthetic, len(real))]
        rng.shuffle(rows)
        right = 0
        for k in range(folds):
            test = rows[k::folds]
            model = train([r for i, r in enumerate(rows) if i % folds != k])
            right += sum(model(g) == y for g, y in test)
        scores.append(right / len(rows))
    return sum(scores) / len(scores)


def messages(path):
    cases = [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]
    return [c['input']['question'] for c in cases if c['slice'] in 'AC' and c['split'] in ('train', 'check')]


def main():
    real = [json.loads(line)['question'] for line in (HERE / 'data/real_cases.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    for path in sys.argv[1:]:
        print(f'{path}: classifier accuracy synthetic vs real = {accuracy(real, messages(HERE / path)):.0%} (50% = indistinguishable)')


if __name__ == '__main__':
    main()
