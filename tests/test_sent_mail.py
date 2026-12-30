import mailbox
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from network_demon import sent_mail, store, importer


class SentMail(unittest.TestCase):
    def test_link_and_review(self):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall'),('Kim'),('Alex Lee'),('Alex Lee')")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'mbox'
            box=mailbox.mbox(path)
            for i,to in enumerate(['"HALL, JO (Student)" <jo.hall@durham.ac.uk>',
                                   'Kim Li <kim.li@example.org>', 'Alex Lee <alex.lee@example.org>',
                                   'President <president@example.org>', 'Ada May <ada.may@example.org>']):
                message=EmailMessage()
                message['From']='me@example.org'
                message['To']=to
                message['Date']='Mon, 7 Dec 2026 10:00:00 +0000'
                message['Message-ID']=f'<{i}@example.org>'
                message['Subject']='Private subject'
                message.set_content('Dear Professor May,\nPrivate content\nJo Hall\nCo-President, Example Society')
                box.add(message)
                box.add(message)
            box.close()
            sent_mail.run(db,path)
            self.assertEqual(db.execute('SELECT count(*) FROM contact_imports').fetchone()[0],0)
            counts=sent_mail.run(db,path,True)['counts']
            self.assertEqual((counts['match'],counts['create'],counts['review']),(1,1,2))
            self.assertEqual(sent_mail.run(db,path,True)['counts']['repeated'],4)
            self.assertEqual(set(map(tuple,db.execute("SELECT contact,value,state FROM claims WHERE kind='role'"))),
                {(1,'Co-President, Example Society','accepted'),(1,'Student','accepted'),(5,'Professor','pending')})
            self.assertFalse(db.execute("SELECT 1 FROM contact_imports WHERE data LIKE '%Private%'").fetchone())
            self.assertEqual(len(list(importer.pending(db))),2)

    def test_email_summaries(self):
        import json
        from types import SimpleNamespace
        from network_demon import workspace,mobile
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        host=SimpleNamespace(db=db,desktop=True,sessions={})
        def ask(q):
            return workspace.action(host,dict(action='ask',question=q,session='test'))
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall'),('Pat Lee')")
            for i,state in [(1,'attached'),(2,'pending')]:
                data=dict(name=['Jo Hall','Pat Lee'][i-1],facts=[],mail=dict(msg=dict(
                    digest='msg',day='2026-01-02',roles=[])))
                db.execute("INSERT INTO contact_imports(source,digest,occurrence,data,state,contact) VALUES ('sent-mail',?,0,?,?,?)",
                           (str(i),json.dumps(data),state,1 if i==1 else None))
        notes={1:{'msg':('email_context','Jo invited you to a robotics workshop.')},
               2:{'msg':('email_topic','You emailed about robotics.')}}
        self.assertEqual(sent_mail.annotate(db,notes)['pending'],1)
        self.assertFalse(db.execute('SELECT 1 FROM claims').fetchone())
        self.assertEqual(sent_mail.annotate(db,notes,True)['linked'],1)
        self.assertEqual(sent_mail.annotate(db,notes,True),{})
        self.assertIn('robotics',ask('How do I know Jo Hall?')['answer'])
        self.assertIn('robotics',ask('What did I discuss with Jo Hall?')['answer'])
        self.assertNotIn('robotics',ask('How did I meet Jo Hall?')['answer'])
        self.assertEqual(len(ask('Who did I email about robotics?')['rows']),1)
        importer.resolve(db,2,target=2)
        self.assertEqual(len(ask('Who have I discussed robotics with?')['rows']),2)
        self.assertNotIn('robotics',json.dumps(mobile.snapshot(db)))
        host.desktop=False
        self.assertNotIn('robotics',json.dumps(ask('Tell me about Jo Hall')))
