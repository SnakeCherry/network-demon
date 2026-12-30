import hashlib
import unittest
from network_demon import recaps, importer, mobile, store
from tests import test_phase16


class Recaps(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.raw=test_phase16.Chats().chat()
        self.key=hashlib.sha256(self.raw).hexdigest()
        self.db.execute("insert into contacts(name) values ('Jo')")
        self.db.execute("""insert into contact_imports(source,digest,occurrence,data)
            values ('whatsapp',?,0,'{"name":"Jo","facts":[],"observations":[]}')""",(self.key,))
        self.db.commit()
        self.data=recaps.checked(self.raw,self.key,[(2,'They mentioned enjoying tennis.','Still playing?')])

    def test_visibility(self):
        recaps.stage(self.db,{self.key:self.data})
        self.assertEqual(recaps.profile(self.db,1),[])
        self.assertNotIn('recap',next(importer.pending(self.db)))
        importer.resolve(self.db,1,1)
        recaps.stage(self.db,{self.key:self.data})
        item,=recaps.profile(self.db,1)
        self.assertEqual(item['day'],'2026-10-27')
        self.assertNotIn('Still playing?',str(mobile.snapshot(self.db)))
        self.assertNotIn('PRIVATE_SENTINEL',str(item))

    def test_evidence(self):
        for digest,line in [(self.key,42),('wrong',2)]:
            with self.assertRaises(ValueError):
                recaps.checked(self.raw,digest,[(line,'Summary','')])

    def test_atomic(self):
        with self.assertRaises(ValueError):
            recaps.stage(self.db,{self.key:self.data,'unknown':self.data})
        self.assertNotIn('recap',self.db.execute('select data from contact_imports').fetchone()[0])

    def test_failure_retry_and_preservation(self):
        import threading
        from unittest.mock import patch
        lock=threading.RLock()
        with patch.object(recaps.intake,'worker',side_effect=OSError):
            self.assertEqual(recaps.automatic(self.db,lock,self.raw),dict(recap_failed=1))
        with patch.object(recaps.intake,'worker') as worker, patch.object(recaps,'analyse',return_value=self.data):
            self.assertEqual(recaps.automatic(self.db,lock,self.raw),dict(memories=1))
            self.assertEqual(recaps.automatic(self.db,lock,self.raw),dict(recap_existing=1))
            self.assertEqual(worker.call_count,1)
        self.assertEqual(recaps.profile(self.db,1),[])
        importer.resolve(self.db,1,1)
        self.assertEqual(len(recaps.profile(self.db,1)),1)

    def test_single_preview_confirmation(self):
        from network_demon import whatsapp
        raw=test_phase16.Chats().chat('[10/29/26, 9:59:07 AM] Jo: I joined the rowing club.')
        preview=whatsapp.ingest(self.db,raw,1)
        self.assertEqual(self.db.execute('select count(*) from contact_imports').fetchone()[0],1)
        whatsapp.ingest(self.db,raw,1,preview['confirmation'])
        self.assertEqual(self.db.execute("select contact from contact_imports where state='attached'").fetchone()[0],1)
        self.db.execute("insert into contacts(name) values ('Pat')")
        self.db.commit()
        with self.assertRaises(ValueError):
            whatsapp.ingest(self.db,raw,2)

    def test_audit_and_ambiguous_references(self):
        from unittest.mock import patch
        batch=[[1,'A','2026-10-01','I built a new kite for our club.'],[2,'B','2026-10-01','I can help you paint it.'],
               [3,'A','2026-10-01','I can bring the paint for the club.']]
        draft=dict(memories=[dict(line=n,summary='They made a new kite.',question='When?') for n in (1,2,3,99)])
        with patch.object(recaps,'predict',side_effect=[draft,dict(keep=[1,2,99])]):
            self.assertEqual([r['line'] for r in recaps.extract(None,batch)],[1])

    def test_legacy_migration_and_reopen(self):
        from network_demon import conversation_store
        import json
        item=dict(name='Jo',facts=[],recap=self.data,
                  observations=[['discussion','Tennis','2026-10-27',2,'accepted']],
                  activity=dict(topics={'Tennis':dict(first='2026-10-27',last='2026-10-28',days=2)}))
        with self.db:
            self.db.execute('update contact_imports set data=?',(json.dumps(item),))
            self.db.execute('pragma user_version=1')
        for _ in range(2):
            conversation_store.migrate(self.db)
            self.assertEqual(recaps.profile(self.db,1),[])
            self.assertEqual(self.db.execute('select count(*) from chat_evidence').fetchone()[0],1)
            self.assertEqual(self.db.execute('select count(*) from chat_topic_mentions').fetchone()[0],1)
            self.assertEqual(self.db.execute('select days from chat_topic_history').fetchone()[0],2)
            self.assertNotIn('recap',json.loads(self.db.execute('select data from contact_imports').fetchone()[0]))
        importer.resolve(self.db,1,1)
        self.assertEqual(recaps.profile(self.db,1)[0]['question'],'Still playing?')
        self.assertFalse(self.db.execute('pragma foreign_key_check').fetchall())

    def test_batch_replay_indexes_topics(self):
        import tempfile
        from pathlib import Path
        from network_demon import whatsapp
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'chat.zip'
            path.write_bytes(self.raw)
            for _ in range(2):
                whatsapp.stage_batch(self.db,[path],'')
                rows=self.db.execute("select label from chat_topic_mentions m join chat_topics t on t.id=m.topic where kind='discussion'").fetchall()
                self.assertEqual(sum(r[0]=='Tennis' for r in rows),1)
