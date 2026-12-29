import tempfile
import unittest
from pathlib import Path

from network_demon import store, whatsapp, importer, import_review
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
