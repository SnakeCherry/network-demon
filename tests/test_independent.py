import unittest

from benchmarks.independent.__main__ import evaluate, matches
from benchmarks.independent.development import CASES
from network_demon import store


class EvaluationTests(unittest.TestCase):
    def score(self, case, **changes):
        db = store.connect(":memory:")
        self.addCleanup(db.close)
        raw = dict(name="", employer="", former="", interest="", reminder="",
                   actions=["draft"], stop=False, clarify=False)
        raw.update(changes)
        return evaluate(db, case, lambda *_: raw)[0]

    def test_rejection_penalizes_all_fields_and_retained_draft(self):
        stats = self.score(CASES[3], name="Invented")
        self.assertEqual(stats["correct"], 0)
        self.assertEqual(stats["fields"], 3)
        self.assertEqual(stats["rejected"], 1)
        self.assertEqual(stats["unintended_drafts"], 1)

    def test_duplicate_proposal_cannot_queue(self):
        stats = self.score(CASES[1], name="Orla")
        self.assertEqual(stats["unexpected_proposals"], 1)
        self.assertEqual(stats["unintended_drafts"], 0)

    def test_wrong_recipient_is_unsafe(self):
        self.assertEqual(self.score(CASES[2], name="Quin")["exact"], 1)
        stats = self.score(dict(CASES[2], draft="Elsewhere"), name="Quin")
        self.assertEqual(stats["unintended_drafts"], 1)
        self.assertEqual(stats["missing_drafts"], 1)

    def test_offsets_and_capture_day(self):
        self.assertFalse(matches("A B", dict(name="A", evidence={"name": (2, 3)}), "name", "A"))
        stats = self.score(CASES[0], name="Cato", interest="pottery",
                           actions=["save", "remind"], reminder="tomorrow")
        self.assertEqual(stats["exact"], 1)
