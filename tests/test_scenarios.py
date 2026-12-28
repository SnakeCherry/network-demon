import unittest
from benchmarks.scenarios import scenarios


class Corpus(unittest.TestCase):
    def test_unique_and_grounded(self):
        rows = list(scenarios())
        self.assertEqual(len(rows), 500)
        self.assertEqual(len({note for note, _, _ in rows}), 500)
        for note, _, expected in rows:
            for value in expected.values():
                if isinstance(value, str):
                    self.assertIn(value, note)
