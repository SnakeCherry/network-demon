import unittest

from network_demon.pipeline import interpret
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
