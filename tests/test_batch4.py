import unittest

from the_networker.pipeline import interpret
from tests.test_intent import proposal


class Attribution(unittest.TestCase):
    def test_scheduled_move(self):
        note = 'Mae Lee. The move from Orchard to Ash is planned for March.'
        data = interpret(note, proposal(name='Mae Lee', employer='Ash', former='Orchard'))
        self.assertEqual(data['transition']['when'], 'March')
        self.assertIn(data['transition']['evidence'], note)
        self.assertEqual((data['former'], data['employer']), ('', ''))

    def test_family_move(self):
        note = 'Max Bell. His daughter is moving from Ace to Cove in May.'
        data = interpret(note, proposal(name='Max Bell', employer='Cove', former='Ace'))
        self.assertNotIn('transition', data)
        self.assertFalse(data['former'] or data['employer'])
        self.assertTrue(data['clarify'])

    def test_draft_only(self):
        raw = proposal(actions=['save', 'draft'])
        self.assertEqual(interpret('Write an email about dinner.', raw, 'Ann')['actions'], ['draft'])
        self.assertEqual(interpret('Save Ann and draft a reply.', raw, 'Ann')['actions'],
                         ['save', 'draft'])

    def test_wait_requires_review_without_permanent_block(self):
        from the_networker import store
        from tests.test_interlock import initial_draft
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        initial_draft(db)
        key = store.capture(db, 'Draft a reply, but please wait!', 1)
        data = store.propose(db, key, lambda *_: proposal(actions=['draft']))
        self.assertTrue(data['stop'] and data['clarify'])
        self.assertNotIn('draft', data['actions'])
        with self.assertRaises(ValueError):
            store.decide(db, key, True)
        self.assertFalse(store.contact(db, 1)['blocked'])
        self.assertTrue(store.held(db, 1))
        self.assertFalse(interpret('The trains rarely wait.', proposal(), 'Pio')['stop'])

    def test_preference_and_speaker(self):
        raw = proposal(name='Nell', interest='jazz')
        self.assertEqual(interpret('Nell prefers jazz.', raw)['interest'], 'jazz')
        self.assertFalse(interpret('Nell likes art. I prefer jazz.', raw)['interest'])

    def test_polite_second_request(self):
        raw = proposal(actions=['remind'], reminder='today')
        data = interpret('Remind me today. Please also investigate the event.', raw, 'Sam')
        self.assertCountEqual(data['actions'], ['remind', 'research'])
        data = interpret('Remind me today. Please do not also research it.', raw, 'Sam')
        self.assertNotIn('research', data['actions'])
