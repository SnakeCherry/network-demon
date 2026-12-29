import unittest
from unittest.mock import patch

from benchmarks import phase19
from network_demon import whatsapp, chat_memory, episodes


class Memory(unittest.TestCase):
    def test_benchmark(self):
        for suite in (phase19.CASES,phase19.CHALLENGE,phase19.OUTGOING):
            result=phase19.score(chat_memory.extract,suite)
            self.assertEqual(result['errors'],{})
            self.assertEqual(result['order_stable'],len(suite))

    def test_attribution(self):
        one='2025-02-01'
        two='2025-04-01'
        incoming=[(one,2,'Yes!'),(one,3,'Dinner at eight.'),(two,5,'Great.')]
        outgoing=[(one,1,'Dinner tonight?'),(two,4,'I love football.')]
        facts=whatsapp.whole_chat(incoming,outgoing)
        self.assertEqual(facts['shared_plan','dinner'],(one,2,'pending'))
        self.assertEqual(facts['shared_topic','dinner'],(one,3,'accepted'))
        self.assertFalse(any(k in ('experience','likes','relationship_event') for k,v in facts))
        activity=chat_memory.summary(incoming,outgoing)
        self.assertEqual((activity['gap'],activity['mutual'],activity['resumed']),(59,2,two))

    def test_solo_outing(self):
        windows=episodes.windows([('2025-02-01',1,'I went to the cinema yesterday.')],
                                 [('2025-02-01',2,'What did you watch?')])
        with patch.object(episodes.intake,'complete',return_value=dict(kind='experience',activity='cinema')) as call:
            self.assertEqual(episodes.propose(None,windows),[])
            call.assert_called_once()
