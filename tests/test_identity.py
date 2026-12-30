import unittest

from the_networker import store, identity, lookup, previews
from tests.test_intent import proposal


class Identity(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def note(self, name='Mary Reed', **kwargs):
        key = store.capture(self.db, f'{name} likes jazz. She works for Oak.')
        store.propose(self.db, key, lambda *_: proposal(name=name, employer='Oak',
                                                       interest='jazz', **kwargs))
        return key

    def test_link_or_keep_distinct(self):
        store.decide(self.db, self.note(), True)
        key = self.note('Mary Reid')
        with self.assertRaises(ValueError):
            store.decide(self.db, key, True, confirm_new=False)
        self.assertEqual(store.decide(self.db, key, True, link=1), 1)
        self.assertEqual(len(store.profile(self.db, 1)['history']), 2)
        self.assertEqual(store.decide(self.db, self.note(), True, confirm_new=True), 2)
        self.assertEqual(len(list(identity.duplicates(self.db))), 1)

    def test_merge_preserves_block(self):
        store.decide(self.db, self.note(), True)
        store.decide(self.db, self.note(), True)
        store.resolve_stop(self.db, store.capture(self.db, 'Stop', 2), 2)
        identity.merge(self.db, 1, 2)
        self.assertEqual(store.matches(self.db, 'Mary Reed'), [1])
        self.assertTrue(store.contact(self.db, 1)['blocked'])
        self.assertEqual(len(store.profile(self.db, 1)['history']), 2)
        with self.assertRaises(ValueError):
            store.capture(self.db, 'Another', 2)

    def test_merge_invalidates_preview(self):
        store.decide(self.db, self.note(), True)
        store.decide(self.db, self.note(), True)
        key = store.capture(self.db, 'Draft a reply.', 2)
        store.propose(self.db, key, lambda *_: proposal(actions=['draft']))
        store.decide(self.db, key, True)
        previews.prepare(self.db, 1, 'gmail', 'mary@example.org', 'Hi')
        identity.merge(self.db, 1, 2)
        self.assertTrue(store.held(self.db, 1))
        with self.assertRaises(ValueError):
            previews.decide(self.db, 1, 'simulate')

    def test_correct(self):
        store.decide(self.db, self.note(), True)
        identity.correct(self.db, 1, 'employer', 'Oak', 'Birch')
        identity.correct(self.db, 1, 'likes', 'jazz', None)
        self.assertFalse(lookup.find(self.db, 'jazz'))
        self.assertFalse(lookup.find(self.db, 'Oak'))
        self.assertTrue(lookup.find(self.db, 'Birch'))
        self.assertIn('Oak', store.profile(self.db, 1)['history'][0]['body'])
        with self.assertRaises(ValueError):
            identity.correct(self.db, 1, 'employer', 'Oak', 'Ash')

    def test_pending_contact_merge_refused(self):
        store.decide(self.db, self.note(), True)
        store.decide(self.db, self.note(), True)
        store.capture(self.db, 'Unreviewed', 2)
        with self.assertRaises(ValueError):
            identity.merge(self.db, 1, 2)
