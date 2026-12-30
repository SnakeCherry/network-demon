import unittest
from the_networker import store
from tests.test_intent import proposal


class Ledger(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(":memory:")
        self.addCleanup(self.db.close)

    def note(self, body, selected=None, **kw):
        key = store.capture(self.db, body, selected)
        store.propose(self.db, key, lambda *_: proposal(**kw))
        return key

    def test_explicit_identity_and_history(self):
        for _ in range(2):
            store.decide(self.db, self.note("Ann likes golf", name="Ann"), True)
        self.assertEqual({r["contact"] for r in store.search(self.db, ["GOLF"])}, {1, 2})
        with self.assertRaises(ValueError):
            store.decide(self.db, 1, True)

    def test_cancellation_is_sticky(self):
        person = store.decide(self.db, self.note("Draft for Ann", name="Ann", actions=["draft"]), True)
        store.decide(self.db, self.note("Research but don't email", person, actions=["research"]), True)
        store.decide(self.db, self.note("Draft again", person, actions=["draft"]), True)
        rows = self.db.execute("SELECT kind,state FROM tasks ORDER BY id")
        self.assertEqual(list(map(tuple, rows)), [("draft", "cancelled"), ("research", "pending")])

    def test_ambiguous_review_rolls_back(self):
        key = self.note("Email him", actions=["draft"])
        with self.assertRaises(ValueError):
            store.decide(self.db, key, True)
        store.decide(self.db, key, False)
        self.assertFalse(list(store.search(self.db, [])))

    def test_profile_and_due_require_acceptance(self):
        from datetime import date
        key = self.note("James enjoys climbing. Remind me tomorrow.", name="James",
                        interest="climbing", reminder="tomorrow", actions=["save","remind"])
        self.assertFalse(list(store.due(self.db, date.max)))
        person = store.decide(self.db, key, True)
        self.assertIn("climbing", store.brief(self.db, person)["preview"])
        self.assertFalse(list(store.due(self.db, date.today())))
        task, = store.due(self.db, date.max)
        store.finish(self.db, task["id"])
        self.assertFalse(list(store.due(self.db, date.max)))
        with self.assertRaises(ValueError):
            store.finish(self.db, task["id"])

    def test_duplicate_cannot_bypass_block(self):
        person = store.decide(self.db, self.note("Don't email Ann", name="Ann"), True)
        self.assertNotIn("preview", store.brief(self.db, person))
        key = self.note("Draft for Ann", name="Ann", actions=["draft"])
        with self.assertRaises(ValueError):
            store.decide(self.db, key, True)

    def test_reconnection_and_intro_sources(self):
        key = self.note("James offered to introduce me to Sarah.", name="James")
        person = store.decide(self.db, key, True)
        self.assertFalse(list(store.reconnect(self.db, 90)))
        item, = store.reconnect(self.db, 0)
        self.assertEqual(item["topics"]["introduction"]["note"], key)
        offer, = store.introductions(self.db)
        self.assertEqual(offer["offer"]["name"], "Sarah")
        self.assertEqual(offer["candidates"], [])
        store.decide(self.db, self.note("Don't reach out", person), True)
        self.assertFalse(list(store.reconnect(self.db, 0)))
        self.assertFalse(list(store.introductions(self.db)))
