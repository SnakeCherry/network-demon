import tempfile
import unittest
from pathlib import Path

from the_networker import store, whatsapp, importer, import_review
from tests import test_phase16


class ChatIdentity(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executemany('INSERT INTO contacts(name) VALUES (?)',[('Jo Hall',),('Sam King',)])
        self.db.commit()
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'chat.zip'

    def stage(self,author,extra=''):
        import io,zipfile
        with zipfile.ZipFile(io.BytesIO(test_phase16.Chats().chat(extra))) as z,zipfile.ZipFile(self.path,'w') as dest:
            for n in z.namelist():
                dest.writestr(n,z.read(n).decode().replace('Jo',author))
        return whatsapp.stage_batch(self.db,[self.path],'Durham')

    def test_review_selection_and_rollback(self):
        self.stage('Jo Hall (Durham)')
        self.stage('Sam King')
        self.stage('Sam')
        rows=list(importer.pending(self.db))
        self.assertEqual([r['suggested'] for r in rows],[1,2,None])
        def approve(pairs):
            import_review.decide(self.db,dict(action='confirm-names',id=0,pairs=pairs,
                version=import_review.snapshot(self.db)['version']))
        with self.assertRaises(ValueError):
            approve([[1,1],[2,1]])
        self.assertEqual(len(list(importer.pending(self.db))),3)
        approve([[1,1],[2,2]])
        self.assertEqual(len(list(importer.pending(self.db))),1)

    def test_continuity(self):
        lines=''.join(f'[11/{day}/26, 9:59:07 AM] Jo: This is a sufficiently descriptive statement number {day}.\n' for day in range(1,4))
        self.stage('Jo',lines)
        importer.resolve(self.db,1,1)
        self.assertEqual(self.stage('Jo',lines+'[11/5/26, 9:59:07 AM] Jo: Tennis!'),{'linked':1})
        self.assertEqual(self.stage('Jo','[11/5/26, 9:59:07 AM] Jo: Different person'),{'pending':1})
        self.assertNotIn('sufficiently descriptive',str(self.db.execute('select data from contact_imports').fetchone()[0]))

    def test_phone(self):
        self.db.execute("insert into claims(contact,kind,value,quote,source,stamp,state) values(1,'phone','+447700900001','','test','','accepted')")
        self.db.commit()
        self.assertEqual(self.stage('+44 7700 900001'),{'linked':1})
        self.assertEqual(self.stage('+44 7700 900002'),{'pending':1})
        self.assertTrue(next(importer.pending(self.db))['unmatched_phone'])

    def test_suggestions_are_local_pending_and_persist(self):
        from the_networker import chat_model, mobile
        from unittest.mock import patch
        import hashlib
        self.stage('Jo','[11/5/26, 9:59:07 AM] Jo: We finished our robotics project.')
        digest=hashlib.sha256(self.path.read_bytes()).hexdigest()
        rows=whatsapp.parse(self.path.read_bytes())[1]
        predictions=[dict(line=1,kind='discussion',value=v) for v in ('robotics','robot','rowing')]
        with patch.object(chat_model.intake,'complete',return_value=dict(facts=predictions)):
            found=chat_model.propose(None,rows[-1:])
        self.assertEqual(found,[['discussion','robotics',rows[-1][0],rows[-1][1]]])
        whatsapp.stage_batch(self.db,[self.path],'Durham',proposals={digest:found})
        whatsapp.stage_batch(self.db,[self.path],'Durham')
        item=next(importer.pending(self.db))
        self.assertNotIn('proposals',item)
        self.assertIn([*found[0],'pending'],item['observations'])
        importer.resolve(self.db,item['id'],1)
        snap=mobile.snapshot(self.db)
        self.assertNotIn('robotics',str(snap))
        self.assertNotIn('PRIVATE_SENTINEL',str(snap))
        self.assertEqual(next(e['days'] for p in snap['people'] for e in p['entries'] if e['kind']=='exchange'),3)
        self.assertEqual(self.db.execute("SELECT state FROM claims WHERE value='robotics'").fetchone()[0],'pending')

    def test_explicit_shared_context(self):
        texts=['I used to work at Pine.', 'We first met at Old Hall.', 'I can help you with coding.',
               'I studied at East College.', 'I used to work at Pine if you remember.']
        result=whatsapp.extract([('2026-02-02',i,t) for i,t in enumerate(texts)])
        self.assertEqual({k for k,v in result if k!='discussion'},{'former','met','offer','education'})
        self.assertEqual(result['former','Pine'][1],0)
