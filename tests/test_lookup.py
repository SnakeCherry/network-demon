import unittest

from network_demon import lookup, store
from tests.test_intent import proposal


class Lookup(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def record(self, note, who=None, **fields):
        key = store.capture(self.db, note, who)
        store.propose(self.db, key, lambda *_: proposal(**fields))
        return store.decide(self.db, key, True)

    def ids(self, query):
        return [person['id'] for person in lookup.find(self.db, query)]

    def test_rank_with_evidence(self):
        self.record('Elle specialises in robotics.', name='Elle')
        self.record('Kai offered to help me with robotics.', name='Kai')
        self.record('Anna loves robotics.', name='Anna', interest='robotics')
        self.record('Ray works on robotics.', name='Ray')
        self.record('Met Eve at school. We discussed robotics.', name='Eve')
        question = 'Who could help me with robotics?'
        self.assertEqual(self.ids(question), [2, 1, 4])
        self.assertEqual(self.ids('Who specialises in robotics?'), [1])
        self.assertEqual(self.ids('Who likes robotics?'), [3])
        self.assertEqual(self.ids('robot'), [])
        self.assertEqual(len(self.ids('robotics')), 5)
        report = lookup.render(lookup.find(self.db, question))
        self.assertIn('Kai offered to help me with robotics', report)
        self.assertIn('note 2', report)
        self.assertFalse(self.db.execute('SELECT * FROM tasks').fetchall())

    def test_separate_names_and_combine_encounters(self):
        a = self.record('Mia likes running.', name='Mia')
        self.record('Mia likes jazz.', name='Mia')
        self.assertEqual(self.ids('Who likes running and jazz?'), [])
        self.record('She enjoys jazz.', a)
        self.assertEqual(self.ids('Who likes running and jazz?'), [a])
        self.assertEqual(len(lookup.people(self.db, 'Mia')), 2)
        self.record('She dislikes jazz.', a)
        self.assertEqual(self.ids('Who likes running and jazz?'), [])
        self.assertEqual(self.ids('Who likes jazz?'), [2])

    def test_work_and_intro(self):
        self.record('Lia moved from Oak to Ash.', name='Lia', former='Oak', employer='Ash')
        self.record('Ray offered to introduce me to Lia.', name='Ray')
        self.assertEqual(self.ids('Who worked at Oak or Ash?'), [1])
        self.assertEqual(self.ids('Who can introduce me to Lia?'), [2])
        report = lookup.render(lookup.people(self.db, '1'))
        self.assertIn('Past employer · Oak', report)
        self.assertIn('Employer at the time · Ash', report)

    def test_hold_suppresses_help_but_keeps_memory(self):
        self.record('Tim specialises in accounting.', name='Tim')
        key = store.capture(self.db, 'Stop messaging Tim.', 1)
        for blocked in (False, True):
            if blocked:
                store.resolve_stop(self.db, key, 1)
            self.assertEqual(self.ids('Who can help with accounting?'), [])
            self.assertEqual(self.ids('accounting'), [1])
            self.assertTrue(lookup.people(self.db, 'Tim')[0]['status'])

    def test_voice_pause(self):
        self.record('Met Sue at work. She likes jazz, we discussed sailing.', name='Sue', interest='jazz')
        self.assertEqual(self.ids('Who likes jazz?'), [1])
        self.assertFalse(self.ids('Who likes sailing?'))
        self.assertIn('Discussed · sailing', lookup.render(lookup.people(self.db, 'Sue')))

    def test_explicit_contact_name(self):
        self.record('Maya Chen loves running.', name='Maya Chen')
        self.assertEqual(lookup.unique_contact(self.db, 'maya chen'), 1)
        with self.assertRaises(ValueError):
            lookup.unique_contact(self.db, 'Maya')
        self.record('Maya Chen enjoys golf.', name='Maya Chen')
        with self.assertRaises(ValueError):
            lookup.unique_contact(self.db, 'Maya Chen')
