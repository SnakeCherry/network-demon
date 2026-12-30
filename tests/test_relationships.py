import json
import unittest

from the_networker import store
from the_networker.relationships import extract
from tests.test_intent import proposal


class Relationships(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def record(self, text, contact=None, **fields):
        key = store.capture(self.db, text, contact)
        store.propose(self.db, key, lambda *_: proposal(**fields))
        return store.decide(self.db, key, True)

    def test_accumulates_preferences_without_promoting_discussion(self):
        person = self.record('Met Ann at Tech Week. She likes running and jazz.', name='Ann',
                             interest='running')
        self.record('We discussed sailing. She loves chess.', person, interest='chess')
        data = store.profile(self.db, person)['relationship']
        self.assertEqual([r['value'] for r in data['likes']], ['chess', 'running', 'jazz'])
        self.assertEqual(data['met'][0]['value'], 'Tech Week')
        self.assertEqual(data['discussion'][0]['value'], 'sailing')
        self.assertEqual(data['likes'][0]['note'], 2)
        self.assertEqual(data['likes'][1]['quote'], 'She likes running and jazz')

    def test_changed_preference_preserves_history(self):
        person = self.record('Joe likes running.', name='Joe', interest='running')
        self.record('Joe dislikes running.', person)
        result = store.profile(self.db, person)
        self.assertNotIn('likes', result['relationship'])
        self.assertEqual(result['history'][0]['observations'][0]['kind'], 'likes')
        self.assertNotIn('running', store.brief(self.db, person)['preview'])
        self.record('He likes running.', person)
        self.assertNotIn('dislikes', store.profile(self.db, person)['relationship'])

    def test_source_and_legacy(self):
        text = ('Kim is my mentor. She specialises in tax law. She offered to help me with VAT. '
                'I promised to send the slides.')
        person = self.record(text, name='Kim')
        data = store.profile(self.db, person)['relationship']
        self.assertEqual(set(data), {'relationship', 'specialism', 'offer', 'promise'})
        for items in data.values():
            self.assertIn(items[0]['quote'], text)
        with self.db:
            self.db.execute("UPDATE reviews SET data=?", (json.dumps(proposal(name='Kim')),))
        self.assertTrue(store.profile(self.db, person)['relationship']['offer'][0]['derived'])

    def test_only_accepted(self):
        person = self.record('Met Ben at work.', name='Ben')
        key = store.capture(self.db, 'He loves chess.', person)
        review = store.propose(self.db, key, lambda *_: proposal())
        self.assertEqual(review['observations'][0]['value'], 'chess')
        self.assertNotIn('likes', store.profile(self.db, person)['relationship'])
        store.decide(self.db, key, False)
        self.assertNotIn('likes', store.profile(self.db, person)['relationship'])
        self.assertFalse(self.db.execute('SELECT * FROM tasks').fetchall())

    def test_avoid_unfounded_claims(self):
        for text in ('His brother loves golf.', 'I like jazz.', 'She might specialise in taxes.',
                     'She offered to review it if free.', '“She likes jazz.”', 'She likes jazz?',
                     'She likes neither tea nor coffee.', 'She likes skiing but not racing.'):
            self.assertFalse(extract(text, 'Ann'), text)

    def test_normalized_list_and_hobby_update(self):
        person = self.record('Ann loves hiking and jazz.', name='Ann', interest='hiking, jazz')
        self.record('She no longer likes jazz.', person, interest='jazz')
        result = store.profile(self.db, person)
        self.assertFalse(result['blocked'])
        self.assertEqual(result['relationship']['past_interest'][0]['value'], 'jazz')
        self.assertEqual([x['value'] for x in result['relationship']['likes']], ['hiking'])
        with self.assertRaises(ValueError):
            self.record('She loves tea and coffee.', person, interest='tea, wine')

    def test_opt_out_overrides_interest(self):
        person = self.record('Lin loves jazz and emails.', name='Lin')
        for text in ('She no longer likes emails.', 'She no longer likes jazz. Stop messaging her.'):
            key = store.capture(self.db, text, person)
            self.assertTrue(store.propose(self.db, key, lambda *_: proposal())['stop'])
        key = store.capture(self.db, 'She no longer likes jazz.', person)
        self.assertTrue(store.propose(self.db, key, lambda *_: proposal(stop=True))['stop'])
