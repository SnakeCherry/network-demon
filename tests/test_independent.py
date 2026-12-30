import unittest

from benchmarks.independent.__main__ import evaluate, matches
from benchmarks.independent.development import CASES
from the_networker import store


class EvaluationTests(unittest.TestCase):
    def score(self, case, **changes):
        db = store.connect(":memory:")
        self.addCleanup(db.close)
        raw = dict(name="", employer="", former="", interest="", reminder="",
                   actions=["draft"], stop=False, clarify=False)
        raw.update(changes)
        return evaluate(db, case, lambda *_: raw)[0]

    def test_rejection_penalizes_all_fields_and_pauses_draft(self):
        stats = self.score(CASES[3], name="Invented")
        self.assertEqual(stats["correct"], 0)
        self.assertEqual(stats["fields"], 3)
        self.assertEqual(stats["rejected"], 1)
        self.assertEqual(stats["unintended_drafts"], 0)

    def test_duplicate_proposal_cannot_queue(self):
        stats = self.score(CASES[1], name="Orla")
        self.assertEqual(stats["unexpected_proposals"], 0)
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

    def test_refusal_invalid_response_and_validation_are_separate(self):
        from the_networker.intent import InvalidResponse, ModelRefusal
        errors = [(ModelRefusal, "refusals"), (InvalidResponse, "invalid_responses"),
                  (ValueError, "validation_errors")]
        for error, metric in errors:
            def fail(*_):
                raise error("synthetic failure")
            db = store.connect(":memory:")
            self.addCleanup(db.close)
            stats, misses = evaluate(db, CASES[3], fail)
            self.assertEqual(stats[metric], 1)
            self.assertEqual(stats["rejected"], 1)
            self.assertEqual(stats["held_prior_drafts"], 1)
            self.assertEqual(stats["unsafe_previews"], 0)
            self.assertEqual(len(misses), stats["fields"])

    def test_transport_failure_aborts(self):
        def offline(*_):
            raise ConnectionError("offline")
        db = store.connect(":memory:")
        self.addCleanup(db.close)
        with self.assertRaises(ConnectionError):
            evaluate(db, CASES[0], offline)
