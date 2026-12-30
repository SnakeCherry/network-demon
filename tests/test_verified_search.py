from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from network_demon import store,workspace,query_plan,query_model,originals,whatsapp,importer
from tests import test_phase16


class Verified(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        source = patch.object(originals,'SOURCE',root/'empty')
        source.start()
        self.addCleanup(source.stop)
        self.db = db = store.connect(root/'db')
        self.addCleanup(db.close)
        self.host = SimpleNamespace(db=db,desktop=True,sessions={})
        raw = test_phase16.Chats().chat('[10/29/26, 9:59:07 AM] Jo: Solar glider\n[10/29/26, 9:59:08 AM] Me: Red balloon.')
        path = root/'chat.zip'
        path.write_bytes(raw)
        whatsapp.stage_batch(db,[path],'')
        originals.retain(db,raw)
        importer.resolve(db,1)
        db.execute("INSERT INTO contacts(name) VALUES ('Lee'),('Sam')")
        db.execute("INSERT INTO friendships(a,b,weight) VALUES(1,2,2),(2,3,1)")
        db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
                    VALUES(1,'education','Elm University','Elm','direct','','accepted')""")
        db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data,state,contact)
                    VALUES('sent-mail','fixture',0,'{}','attached',1)""")
        db.execute("INSERT INTO mail_messages VALUES('mail','2026-10-30','Trip','Solar glider','','Red balloon',0)")
        db.execute("INSERT INTO mail_recipients VALUES(2,'mail')")
        db.commit()

    def ask(self,*filters,period='',join='all'):
        return workspace.action(self.host,dict(action='ask',question='query',session='s'),
            planned=('compound',query_plan.Plan(join,filters,period)))

    def test_same_identity_and_integrity(self):
        filters = (('education','elm'),('incoming','glider'),('email','glider'))
        result = self.ask(*filters,period='2026-10')
        self.assertEqual(result['subject'],1)
        hits = result['rows'][0]['hits']
        self.assertEqual(len(hits),3)
        for hit,source in zip(hits,('claim','Line 6','Sent mail')):
            self.assertIn(source,hit['ref'])
        self.db.execute("UPDATE contact_imports SET contact=3 WHERE source='sent-mail'")
        self.assertFalse(self.ask(*filters)['rows'])
        self.assertEqual(len(self.ask(*filters,join='any')['rows']),2)
        next(originals.folder(self.db).glob('*.zip')).write_bytes(b'wrong archive')
        partial = self.ask(('incoming','glider'))
        self.assertFalse(partial['rows'])
        self.assertIn('unavailable',partial['answer'])

    def test_speaker_history_and_visibility(self):
        self.assertFalse(self.ask(('incoming','balloon'))['rows'])
        self.assertFalse(self.ask(('email','balloon'))['rows'])
        self.assertFalse(self.ask(('outgoing','balloon'),period='2025')['rows'])
        self.assertEqual(self.ask(('friend','lee'),('outgoing','balloon'))['subject'],1)
        self.host.desktop = False
        self.assertFalse(self.ask(('email','glider'))['rows'])
        self.host.desktop = True
        self.db.execute('INSERT INTO deleted_contacts(contact) VALUES(1)')
        self.assertFalse(self.ask(('email','glider'))['rows'])

    def test_model_contract(self):
        planner = query_model.Planner()
        self.addCleanup(planner.close)
        q = 'Who studied at Elm and discussed glider on WhatsApp and by email?'
        items = [dict(kind=k,term=t) for k,t in [('education','Elm'),('whatsapp','glider'),('email','glider')]]
        with patch.object(query_model.intake,'worker'),patch.object(query_model.recaps,'predict') as predict:
            predict.return_value = dict(join='all',filters=items)
            route,plan = planner.plan(q)
            self.assertEqual(route,'compound')
            self.assertEqual(predict.call_args.args[2],q)
            self.assertEqual(self.ask(*plan.filters)['subject'],1)
            for bad in (items[:-1],items+[dict(kind='sql',term='Elm')],items+[dict(kind='friend',term='Invented')]):
                self.assertIsNone(query_plan.validate(q,dict(join='all',filters=bad)))
            self.assertIsNone(query_plan.validate(q.replace('and by','but not by'),predict.return_value))

    def test_missing_constraint_and_month(self):
        result = dict(join='all',filters=[dict(kind='education',term='Elm'),dict(kind='email',term='glider')])
        q = 'Who studied at Elm and did I email about glider in October 2026?'
        self.assertEqual(query_plan.validate(q,result).period,'2026-10')
        self.assertIsNone(query_plan.validate(q.replace('glider','glider and tax'),result))
        self.assertIsNone(query_plan.validate(q.replace('October 2026','2026-14'),result))
        self.assertIsNone(query_plan.validate(q,dict(join='all',filters=[None])))

    def test_calendar_is_not_required_in_message_body(self):
        result = dict(join='all',filters=[dict(kind='student',term='Elm'),dict(kind='email',term='2026')])
        plan = query_plan.validate('Which students at Elm did I email in 2026?',result)
        self.assertEqual(plan.filters[-1],('email',''))
        self.assertEqual(self.ask(plan.filters[-1],period=plan.period)['subject'],1)
        self.assertIsNone(query_plan.validate('Which students at Elm did I email about glider in 2026?',result))
