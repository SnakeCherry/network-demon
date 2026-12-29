import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from network_demon import deep_chat as deep, enrichment, importer, mobile, store, whatsapp
from tests import test_phase16

DAY='2025-01-01'


class DeepProfiles(unittest.TestCase):
    def test_grounding(self):
        batch=[(DAY,99,'A','My employer is Blue Birch.'),(DAY,100,'B','I am a designer.')]
        def fact(i,value):
            return deep.grounded(batch,dict(line=i,kind='employer',value=value))
        self.assertIsNone(fact(2,'designer'))
        self.assertIsNone(fact(0,'Birch'))
        self.assertIsNone(fact(1,'Birc'))
        self.assertIsNone(fact(1,'Oak'))
        self.assertEqual(fact(1,'Blue Birch'),('employer','Blue Birch',DAY,99))

    def test_wrong_person_and_decline(self):
        incoming=[(DAY,1,'My flatmate enjoys cricket.'),(DAY,2,'Shall we go for dinner?')]
        rows=[('likes','cricket',DAY,1),('shared_plan','dinner',DAY,2)]
        self.assertFalse(list(deep.filter_results(incoming,[(DAY,3,'Sorry, another time.')],rows)))
        self.assertEqual(list(deep.filter_results(incoming,[(DAY,3,'Sure!')],rows)),
                         [('shared_plan','dinner',DAY,3)])

    def test_changed_preference(self):
        result=whatsapp.whole_chat([(DAY,1,'I like painting.'),(DAY,2,'I stopped enjoying painting recently.')],[])
        self.assertNotIn(('likes','painting'),result)
        self.assertEqual(result['past_interest','painting'],(DAY,2,'accepted'))

    def test_checkpoint_review(self):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("INSERT INTO contacts(name) VALUES('Jo')")
        db.commit()
        raw=test_phase16.Chats().chat('[11/05/26, 9:59:07 AM] Jo: My employer is Maple Works.')
        key=hashlib.sha256(raw).hexdigest()
        _,rows=whatsapp.parse(raw)
        with patch.object(deep.intake,'complete',return_value=dict(facts=[
                dict(line=len(next(deep.windows(rows,[]))),kind='employer',value='Maple Works')])):
            predictions=deep.analyse(None,rows,[])
        self.assertTrue(predictions)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'test.zip'
            path.write_bytes(raw)
            whatsapp.stage_batch(db,[path],'Durham',deep={key:predictions})
            whatsapp.stage_batch(db,[path],'Durham')
            pending=next(importer.pending(db))
            self.assertNotIn('deep_facts',pending)
            importer.resolve(db,pending['id'],1)
            self.assertNotIn('Maple Works',str(mobile.snapshot(db)))
            row=db.execute("SELECT id FROM claims WHERE value='Maple Works'").fetchone()
            enrichment.review(db,row['id'],'reject',contact=1)
            whatsapp.stage_batch(db,[path],'Durham',deep={key:predictions})
            self.assertEqual([r[0] for r in db.execute("SELECT state FROM claims WHERE value='Maple Works'")],['rejected'])

    def test_interest_needs_evidence(self):
        rows=[(DAY,1,'The pottery class is full.')]
        self.assertIsNone(deep.preference('likes','pottery',1,rows))
        rows.append(('2025-01-05',3,'Another pottery class this week.'))
        self.assertEqual(deep.preference('likes','pottery',1,rows)[0],'recurring')
        rows.append(('2025-02-01',4,'I love pottery.'))
        self.assertEqual(deep.preference('likes','pottery',1,rows),('likes','2025-02-01',4))
        rows.append(('2025-03-01',5,'I quit pottery.'))
        self.assertIsNone(deep.preference('likes','pottery',1,rows))
        self.assertEqual(deep.preference('past_interest','pottery',5,rows)[0],'past_interest')
