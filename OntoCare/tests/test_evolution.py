import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evolution'))
import dgm  # noqa: E402
import sandbox  # noqa: E402


def variant(ident, score):
    return {'id': ident, 'dev': {'score': score}}


class SelectionTests(unittest.TestCase):
    def test_probabilities_form_a_distribution_and_keep_every_variant_alive(self):
        probabilities = dgm.selection_probabilities([variant('a', 0.5), variant('b', 0.7), variant('c', 0.9)], {})
        self.assertAlmostEqual(sum(probabilities), 1.0)
        self.assertTrue(all(p > 0 for p in probabilities))
        self.assertLess(probabilities[0], probabilities[2])

    def test_children_reduce_the_chance_of_being_picked(self):
        pool = [variant('a', 0.8), variant('b', 0.8)]
        probabilities = dgm.selection_probabilities(pool, {'a': 3})
        self.assertAlmostEqual(probabilities[0] * 4, probabilities[1])


class GuardTests(unittest.TestCase):
    def test_rejects_escape_routes(self):
        body = 'def retrieve(pn, text, sources, limit=3):\n    return []\n'
        for name, code in {
            'import': 'import os\n' + body,
            'from import': 'from pathlib import Path\n' + body,
            'open': body + 'open("x")\n',
            'dunder': body + 'x = ().__class__\n',
            'entry id': body + 'x = "r-148"\n',
        }.items():
            with self.subTest(name):
                self.assertIsNotNone(sandbox.check(code))
        self.assertIsNone(sandbox.check('import re\n' + body))

    def test_rejects_a_copied_dev_query(self):
        code = 'Q = "the robot keeps showing offline"\ndef retrieve(pn, text, sources, limit=3):\n    return []\n'
        self.assertIn('copied', sandbox.check(code, ['why does the robot keeps showing offline in the app']))
        self.assertIsNone(sandbox.check(code, ['something unrelated']))

    def test_sandbox_rejects_entries_outside_the_product_scope(self):
        with tempfile.NamedTemporaryFile('w', suffix='.py', delete=False) as handle:
            handle.write('def retrieve(pn, text, sources, limit=3):\n    return list(sources)[:3]\n')
        try:
            self.assertIn('ontology violation', sandbox.score(handle.name, 'dev')['error'])
        finally:
            Path(handle.name).unlink()


if __name__ == '__main__':
    unittest.main()
