from unittest import TestCase
from unittest.mock import Mock
from types import SimpleNamespace
from the_networker import encounters,lookup,mobile,store,workspace


class Encounters(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.server=SimpleNamespace(db=self.db,desktop=True,planner=Mock())
        self.entry=dict(action='save-encounter',name='Jo Lake',event='Night Market',topic='Bread making',
                        followup='Share sourdough recipe',create=True,reviewed=[])

    def save(self,**changes):
        return workspace.action(self.server,dict(self.entry,**changes))

    def test_name_only_repeat_and_existing_person(self):
        r=self.save()
        self.assertTrue(r['created'])
        self.assertEqual([row['id'] for row in lookup.find(self.db,'Who did I meet at Night Market?')],[r['id']])
        self.assertNotIn('Bread making',str(mobile.snapshot(self.db)))
        self.assertNotIn('Share sourdough',str(mobile.snapshot(self.db)))
        with self.assertRaises(ValueError):
            self.save()
        other=self.save(target=r['id'],expected=r['name'])
        self.assertFalse(other['created'])
        self.assertFalse(other['details'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM shared_events').fetchone()[0],1)
        self.assertFalse(self.db.execute('SELECT 1 FROM friendships').fetchone())
        self.assertFalse(self.db.execute('SELECT 1 FROM pair_status').fetchone())

    def test_namesakes_and_changed_name(self):
        first=self.save()
        second=self.save(reviewed=encounters.candidates(self.db,'Jo Lake'),event='Book Club')
        self.assertNotEqual(first['id'],second['id'])
        with self.assertRaises(ValueError):
            self.save(name='Jo',target=first['id'],expected='Jo Hall')
        self.save(name='Jo',target=second['id'],expected=second['name'],event='Cookery')
        self.assertEqual([p['id'] for p in lookup.find(self.db,'Who did I meet at Cookery?')],[second['id']])

    def test_suggestion_grounding(self):
        self.server.planner.predict.return_value=dict(intent='meeting',name='Jo',event='South',
                                                     topic='robots',followup='an invented action')
        e=encounters.propose(self.server,'I met Jo at North and we discussed robots')
        self.assertEqual(e['entry'],dict(name='Jo',event='',topic='robots',followup=''))
        self.assertIsNone(encounters.propose(self.server,'I met Lee at South'))
        self.assertFalse(self.db.execute('SELECT 1 FROM contacts').fetchone())

    def test_multiline_notes_and_atomic_rejection(self):
        with self.assertRaises(ValueError):
            self.save(topic='A\0B')
        self.assertFalse(self.db.execute('SELECT 1 FROM contacts').fetchone())
        self.assertIn('Bread making',self.save(topic='Bread\nmaking')['details'])
