import unittest
from unittest.mock import patch
from benchmarks.dialogue13 import setup
from network_demon import conversation, mobile, semantic, store


class Routing(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        setup(self.db)
        self.trace={}
        self.session=conversation.Session(self.db)

    def ask(self,q):
        return self.session.answer(q,related='auto',trace=self.trace)[0]

    def test_bypass(self):
        with patch.object(semantic,'similarity',side_effect=AssertionError('unexpected call')):
            self.assertIn('Jo Hall',self.ask('Who can help with Oak?'))
            self.assertIn('Jo Hall',self.ask('Who can help with ML?'))
            self.assertIn('positive',self.ask('Who can help with robotics but not sensors?'))
            self.assertIn('No matching',self.ask('Who studied at Nowhere?'))
            self.assertEqual(self.trace['models'],[])

    def test_offline(self):
        with patch.object(semantic,'encoder',side_effect=semantic.ModelUnavailable('No weights')):
            self.assertIn('unavailable',self.ask('Who can help with photovoltaics?'))
            self.assertEqual(self.trace['models'],[])
            with self.assertRaises(semantic.ModelUnavailable):
                conversation.answer(self.db,'Who can help with photovoltaics?',related=True)

    def test_scope(self):
        with patch.object(semantic,'similarity',return_value=[0.88]) as score:
            self.ask('Who likes chess?')
            self.ask('Which of those work at Oak?')
            reply=self.ask('Which of them can help with statistical prediction?')
            score.assert_called_once_with('statistical prediction',['machine learning'])
            self.assertIn('Jo Hall',reply)
            self.assertEqual(self.trace['models'],['MiniLM'])

    def test_prepared(self):
        def score(topic,values):
            return [.8 if v=='solar power' else .1 for v in values]
        with patch.object(semantic,'similarity',side_effect=score):
            people=mobile.snapshot(self.db,topics=['photovoltaics'])['people']
            self.assertEqual([(p['id'],e['related']) for p in people for e in p['entries'] if 'related' in e],
                             [(3,{'photovoltaics':.8})])
