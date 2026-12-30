from collections import OrderedDict
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from the_networker import export_reader, ingest, store, workspace


class ExportTests(unittest.TestCase):
    def setUp(self):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.executemany('INSERT INTO contacts(name) VALUES(?)',[('Sam West',),('Sam East',),('Jo Lake',)])
        self.host=SimpleNamespace(db=db,lock=RLock(),desktop=True,planner=Mock(),
                                  import_drafts=OrderedDict(),sessions=OrderedDict())
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'export'
        self.path.write_text('[{"date":"2022-07-04","text":"Sam West and Jo Lake worked at Pine."}]')

    def draft(self,kind='employer',value='Pine',people=('Sam West',),filename='one.json'):
        self.host.planner.predict.return_value=dict(findings=[dict(
            rows=[1],people=list(people),kind=kind,value=value,followup='How did it go?')])
        return ingest.preview(self.host,self.path,filename)

    def save(self,draft,ids=(1,),keep=False):
        return ingest.save(self.host,dict(token=draft['token'],selected=[dict(
            index=0,ids=list(ids),value=draft['findings'][0]['value'],keepBoth=keep)]))

    def test_repeat(self):
        first=self.draft()
        self.assertFalse(store.profile(self.host.db,1)['claims'])
        self.save(first)
        with self.assertRaises(ValueError):
            self.save(first)
        self.path.write_text('sender,message\nSam West,I work at Pine.')
        other=self.draft(value='PINE!',filename='two.csv')
        self.assertTrue(other['findings'][0]['duplicate'])
        self.assertEqual(self.save(other)['repeated'],1)
        result=workspace.action(self.host,dict(action='ask',session='s',question='Tell me about Sam West'))
        fact,=result['rows'][0]['entries']
        self.assertEqual(len(fact['sources']),2)
        self.assertEqual(fact['date'],'2022-07-04')
        self.assertEqual(fact['followup'],'How did it go?')

    def test_conflict(self):
        self.save(self.draft())
        other=self.draft(value='River')
        self.assertIn('2022',other['findings'][0]['previous'][0])
        with self.assertRaises(ValueError):
            self.save(other)
        self.assertEqual(len(store.profile(self.host.db,1)['claims']),1)
        self.save(other,keep=True)
        self.assertEqual(len(store.profile(self.host.db,1)['claims']),2)

    def test_identity(self):
        self.assertFalse(self.draft(people=['Not Here'])['findings'])
        draft=self.draft(people=['Sam'])
        self.assertEqual(len(draft['findings'][0]['options'][0]),2)
        with self.assertRaises(ValueError):
            self.save(draft,[3])
        with self.host.db:
            self.host.db.execute("UPDATE contacts SET name='Alex East' WHERE id=2")
        with self.assertRaises(ValueError):
            self.save(draft)

    def test_shared(self):
        make=lambda:self.draft('memory','Worked together',['Sam West','Jo Lake'])
        self.save(make(),[1,3])
        self.assertEqual(self.save(make(),[1,3])['repeated'],1)
        self.assertEqual(len(store.profile(self.host.db,3)['claims']),1)
        self.assertFalse(list(self.host.db.execute('SELECT * FROM active_friendships')))

    def test_readers(self):
        self.assertEqual(export_reader.read_text('BEGIN:VCARD\nFN:Jo Lake\nEND:VCARD')[0][0][0],'apple')
        _,groups=export_reader.read_text('BEGIN:VCALENDAR\nBEGIN:VEVENT\nSTATUS:CANCELLED\nSUMMARY:Lunch\nEND:VEVENT')
        self.assertEqual(list(export_reader.batches(groups)),[])
        _,groups=export_reader.read_text('CONVERSATION ID,FROM\n1,Sam\n2,Jo')
        self.assertEqual(len(list(export_reader.batches(groups))),2)
