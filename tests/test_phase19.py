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

    def test_review_and_mobile_boundaries(self):
        import tempfile
        from pathlib import Path
        from network_demon import enrichment, importer, mobile, store
        from tests.test_phase16 import Chats
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("INSERT INTO contacts(name) VALUES('Jo')")
        db.commit()
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'episode.zip'
            path.write_bytes(Chats().chat(
                '[11/15/26, 9:59:07 AM] Me: Tennis tomorrow?\n'
                '[11/16/26, 9:59:07 AM] Jo: Thanks for playing together yesterday!\n'
                '[11/17/26, 9:59:07 AM] Jo: We became friends.\n'))
            whatsapp.stage_batch(db,[path],'Durham')
            importer.resolve(db,1,1)
            before=mobile.snapshot(db)
            for token in ('PRIVATE_SENTINEL','relationship_event','experience','recurring','playing together'):
                self.assertNotIn(token,str(before))
            for row in db.execute("SELECT * FROM claims WHERE state='pending'").fetchall():
                action='reject' if row['kind']=='relationship_event' else 'accept'
                enrichment.review(db,row['id'],action,contact=1)
            whatsapp.stage_batch(db,[path],'Durham')
            entries=mobile.snapshot(db)['people'][0]['entries']
            self.assertFalse(any(e['kind']=='relationship_event' for e in entries))
            self.assertEqual(next(e for e in entries if e['kind']=='experience')['value'],'tennis')
            self.assertEqual(next(e for e in entries if e['kind']=='recurring')['days'],2)
