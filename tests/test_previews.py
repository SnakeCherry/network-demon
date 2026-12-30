import unittest

from the_networker import previews, store
from tests.test_intent import proposal


class Preview(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        key = store.capture(self.db, 'Draft for Ann')
        store.propose(self.db, key, lambda *_: proposal(name='Ann', actions=['draft']))
        store.decide(self.db, key, True)

    def prepare(self, channel='gmail', **event):
        return previews.prepare(self.db, 1, channel, 'ann@example.org', 'Hi Ann', **event)['preview']

    def test_edit_and_unknown(self):
        old, new = self.prepare(), self.prepare()
        with self.assertRaises(ValueError):
            previews.decide(self.db, old, 'simulate')
        self.assertFalse(previews.decide(self.db, new, 'uncertain')['sent'])
        with self.assertRaises(ValueError):
            previews.decide(self.db, new, 'simulate')
        with self.assertRaises(ValueError):
            self.prepare()

    def test_manual_and_reply(self):
        key = self.prepare('linkedin')
        with self.assertRaises(ValueError):
            previews.decide(self.db, key, 'simulate')
        previews.decide(self.db, key, 'reply')
        with self.assertRaises(ValueError):
            self.prepare()

    def test_stale(self):
        key = self.prepare()
        store.dismiss_hold(self.db, store.capture(self.db, 'Other'))
        with self.assertRaises(ValueError):
            previews.decide(self.db, key, 'simulate')

    def test_event_once(self):
        key = self.prepare('calendar', start='2027-01-01T10:00Z', end='2027-01-01T11:00Z')
        previews.decide(self.db, key, 'simulate')
        with self.assertRaises(ValueError):
            previews.decide(self.db, key, 'simulate')
