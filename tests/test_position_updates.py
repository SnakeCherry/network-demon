from collections import OrderedDict
from threading import RLock
from types import SimpleNamespace
from unittest import TestCase

from the_networker import chat_capture, ingest, query_plan, store, verified_search


class Updates(TestCase):
    def setUp(self):
        db=self.db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES('Jo Lake')")
        self.host=SimpleNamespace(db=db,lock=RLock(),captures=OrderedDict(),import_drafts=OrderedDict(),desktop=True)

    def job(self,org,title):
        return verified_search.search(self.db,query_plan.Plan('all',(('employer',org),('role',title))))['rows']

    def chat(self,org,title):
        changes=[dict(kind=k,people=['Jo'],value=v,inferred=False) for k,v in [('employer',org),('role',title)]]
        return chat_capture.interpret(self.host,dict(text=f'Jo works as {title} at {org}',session='s'),
                                      personal=dict(intent='add',changes=changes))

    def test_promotions_moves_and_replay(self):
        for org,title in [('Oak','Engineer'),('Oak','Director'),('Cedar','Director')]:
            draft=self.chat(org,title)
            self.assertEqual(len(draft['changes']),2)
            chat_capture.save(self.host,dict(session='s',token=draft['token'],selected=[0,1]))
            self.assertTrue(self.job(org,title))
            self.assertNotIn('token',self.chat(org,title))
        self.assertFalse(self.job('Cedar','Engineer'))
        self.assertTrue(self.job('Oak','Engineer'))
        draft=self.chat('Oak','Manager')
        chat_capture.save(self.host,dict(session='s',token=draft['token'],selected=[1]))
        self.assertFalse(self.job('Oak','Manager'))

    def review(self,fields,filename='file'):
        results=[dict(kind=k,names=['Jo Lake'],value=v,source='csv',rows=[1],date='',followup='')
                 for k,v in fields]
        return ingest.review(self.host,filename,filename,results,['csv'])

    def save(self,draft,keep=True,value=None):
        return ingest.save(self.host,dict(token=draft['token'],selected=[
            dict(index=i,ids=[1],value=value or r['value'],keepBoth=keep) for i,r in enumerate(draft['findings'])]))

    def test_export_pair_deduplication(self):
        for org,title in [('Birch','Clerk'),('Spruce','Clerk'),('Spruce','Director')]:
            fields=[('employer',org),('role',title)]
            draft=self.review(fields)
            self.assertFalse(any(row['duplicate'] for row in draft['findings']))
            self.assertEqual(self.save(draft)['saved'],2)
            self.assertTrue(self.job(org,title))
            self.assertEqual(self.save(self.review(fields,'again'))['repeated'],2)
        self.assertFalse(self.job('Birch','Director'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM export_sources').fetchone()[0],12)

    def test_edited_duplicate_and_newer_conflict(self):
        self.save(self.review([('location','Paris')]))
        draft=self.review([('location','Paris')])
        self.assertEqual(draft['findings'][0]['prior'][1][0]['value'],'Paris')
        with self.assertRaises(ValueError):
            self.save(draft,keep=False,value='Berlin')
        self.save(self.review([('location','Oslo')]))
        with self.assertRaisesRegex(ValueError,'profile changed'):
            self.save(draft,keep=True,value='Berlin')
        self.save(self.review([('location','Paris')]),keep=True,value='Berlin')
