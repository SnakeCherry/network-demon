import json
import tempfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

from the_networker import (evidence, graph, importer, lookup, mobile, query_model,
                           query_plan, store, study_search, temporal_graph,
                           verified_search, workplace, workspace)


class Positions(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = store.connect(self.folder/'db')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.executemany('INSERT INTO contacts(name) VALUES (?)',
                                [('Pat Lee',), ('Sam North',), ('Jo Durham',), ('Kim West',)])

    def claim(self, key, kind, value, source, state='accepted', day='2026-10-03'):
        return self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,created)
                                  VALUES (?,?,?,'fixture',?,'',?,?)""",
                               (key,kind,value,source,state,day)).lastrowid

    def directory(self,key,role,origin='directory',address=None):
        address = address or f'person{key}@durham.ac.uk'
        message = dict(roles=[[origin,role]],day='2024-10-01')
        data = dict(facts=[['email',address]],mail={'first':message,'second':dict(message,day='2026-10-02')})
        with self.db:
            self.db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data,contact,state)
                                VALUES('sent-mail',?,0,?,?,'attached')""",(str(key),json.dumps(data),key))
            self.claim(key,'email',address,'import:sent-mail')
            self.claim(key,'role',role,'import:sent-mail:'+origin+':first',day=message['day'])

    def position(self, org, title):
        return verified_search.search(self.db,query_plan.Plan('all',(('role',title),('employer',org))))['rows']

    def test_legacy_retirement_is_idempotent_and_auditable(self):
        with self.db:
            for k,state in [(1,'accepted'),(2,'pending')]:
                self.claim(k,'employer','Durham University','import:durham-default',state)
            self.claim(3,'employer','Durham University','manual')
        for _ in range(2):
            with store.connect(self.folder/'db') as db:
                self.addCleanup(db.close)
                self.assertEqual([p['id'] for p in lookup.find(db,'Who works at Durham?')],[3])
                self.assertEqual(db.execute("""SELECT count(*) FROM evidence_versions WHERE origin='claims'
                    AND retired_at IS NOT NULL AND payload->>'source'='import:durham-default'""").fetchone()[0],2)
                self.assertFalse(temporal_graph.snapshot(db)[1].get(1))
                evidence.audit(db)

    def test_staff_student_and_address_only(self):
        self.directory(1,'Student')
        self.directory(2,'Assistant Prof.','signature')
        with self.db:
            self.claim(3,'email','other@durham.ac.uk','manual')
            self.claim(3,'met','Durham','manual')
        self.directory(4,'Student Support Officer','signature')
        self.assertEqual([p['id'] for p in lookup.find(self.db,'Who works at Durham?')],[2])
        self.assertEqual([p['id'] for p in lookup.find(self.db,'Who studied at Durham?')],[1])
        self.assertEqual([p['id'] for p in self.position('Durham','assistant professor')],[2])
        self.assertFalse(self.position('Durham','associate professor'))
        self.assertFalse(lookup.find(self.db,'Who currently works at Durham?'))
        self.assertIn('1 contact with',study_search.search(self.db,'Durham',date(2026,12,1))['answer'])
        self.assertNotIn('@durham.ac.uk',json.dumps(mobile.snapshot(self.db)))
        data=graph.build(self.db)
        edges=[e for e in data['edges'] if e['kind'] in ('education','affiliation')]
        self.assertEqual({e['target'] for e in edges},{'education:durham university'})
        self.assertEqual({e['position']['title'] for e in edges},{'Student','Assistant Prof.'})
        self.assertIn('Possible link',graph.explain(data,'Pat Lee','Sam North'))
        with self.db:
            self.db.execute("UPDATE claims SET state='revoked' WHERE kind='email' AND contact=2")
            self.db.execute("UPDATE claims SET state='revoked' WHERE kind='role' AND contact=1")
        self.assertFalse(self.position('Durham','Assistant Prof'))
        self.assertFalse(study_search.search(self.db,'Durham')['rows'])

    def test_concurrent_jobs_and_study_do_not_cross_join(self):
        for org,title in [('York University','Lecturer'),('University of Durham','Assistant Professor')]:
            workplace.save(self.db,1,dict(person='Pat Lee',company=org,role=title,source='direct',confirmed=True))
        with self.db:
            self.claim(1,'education','York University','current-study:1')
            self.db.execute("UPDATE claims SET created='2019-01-01' WHERE value IN ('York University','Lecturer') AND source LIKE 'workcheck:%'")
        self.assertFalse(self.position('York','Assistant Professor'))
        self.assertEqual(len(self.position('Durham','Asst. Prof.')),1)
        self.assertEqual(len(lookup.find(self.db,'Who runs Assistant Prof?')),1)
        self.assertEqual(len(lookup.find(self.db,'Who studied at York?')),1)
        self.assertFalse(lookup.find(self.db,'Who currently works at York?'))
        host=SimpleNamespace(db=self.db,desktop=True,sessions={})
        result=workspace.action(host,dict(action='ask',session='s',question='Who currently works at Durham University?'))
        self.assertEqual(result['rows'][0]['entries'][0]['position']['title'],'Assistant Professor')
        self.assertEqual(query_model.rewrite('Who works at Durham?',('work_now','Durham')),'Who works at Durham')
        self.assertTrue(query_plan.compound('Do I know any assistant professors at Durham?'))

    def test_normalised_role_still_requires_a_literal_witness(self):
        result = dict(join='any',filters=[dict(kind='role',term='assistant prof'),dict(kind='employer',term='Durham')])
        question = 'Do I know any assistant professors at Durham?'
        plan = query_plan.validate(question,result)
        self.assertEqual(plan.join,'all')
        self.assertIn(('role','assistant professors'),plan.filters)
        self.assertIsNone(query_plan.validate(question.replace('assistant','associate'),result))

    def test_contact_records_keep_profession_and_study_separate(self):
        path=self.folder/'people.csv'
        path.write_text('Name,Organization 1 - Name,Organization 1 - Title,Organization 2 - Name,Organization 2 - Title\n'
                        'Ada Root,Durham University,Student,Oak,Analyst\n'
                        'Lin Doe,Durham University,,,\n')
        importer.run(self.db,[('google',path)],True)
        self.assertFalse(lookup.find(self.db,'Who works at Durham?'))
        self.assertEqual([p['name'] for p in lookup.find(self.db,'Who studied at Durham?')],['Ada Root'])
        self.assertEqual([p['name'] for p in self.position('Oak','Analyst')],['Ada Root'])
        self.assertFalse(self.position('Durham','Analyst'))
        self.assertEqual(lookup.describe(self.db,6)['entries'][0]['kind'],'institution')
