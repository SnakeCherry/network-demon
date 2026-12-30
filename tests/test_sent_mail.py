from unittest.mock import patch
import mailbox
import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from the_networker import sent_mail, store, importer


class SentMail(unittest.TestCase):
    @patch("the_networker.mail_analysis.analyse",side_effect=lambda jobs: {key:None for key in jobs})
    def test_link_and_review(self,analyse):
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
        from the_networker import workspace,mobile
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

    def test_automatic_replay_and_retry(self):
        from the_networker import mail_analysis
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'mbox'
            def write(n):
                box=mailbox.mbox(path)
                message=EmailMessage()
                message['To']='Jo Hall <jo.hall@example.org>'
                message['From']='me@example.org'
                message['Date']='Mon, 7 Dec 2026 10:00:00 +0000'
                message['Message-ID']=f'<{n}@example.org>'
                message.set_content('I am requesting feedback on our science fair workshop plan.\nFrom: Other <else@example.org>\nSubject: Re\nDo not attribute this.')
                box.add(message)
                box.close()
            write(1)
            with patch.object(mail_analysis,'analyse',return_value={}) as model:
                preview=sent_mail.run(db,path)
                model.assert_not_called()
                result=sent_mail.run(db,path,True,confirmation=preview['confirmation'])
                self.assertEqual(result['counts']['analysis_failed'],1)
                self.assertNotIn('attribute',str(model.call_args))
                with self.assertRaises(ValueError):
                    sent_mail.run(db,path,True,confirmation=preview['confirmation'])
            def summary(jobs):
                return {d:['email_topic','You requested feedback on the science fair.'] for d in jobs}
            with patch.object(mail_analysis,'analyse',side_effect=summary):
                self.assertEqual(sent_mail.run(db,path,True)['counts']['summarised_messages'],1)
                write(2)
                self.assertEqual(sent_mail.run(db,path,True)['counts']['summarised_messages'],1)
                self.assertEqual(sent_mail.run(db,path,True)['counts']['repeated'],1)
            self.assertEqual(db.execute("SELECT count(*) FROM claims WHERE kind='email_topic'").fetchone()[0],2)
            self.assertEqual(db.execute("SELECT count(*) FROM contacts").fetchone()[0],1)
            self.assertNotIn('workshop plan',db.execute('SELECT data FROM contact_imports').fetchone()[0])

    def test_separate_profile(self):
        from the_networker import import_review
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data)
                  VALUES ('apple','one',0,'{"unnamed":true,"name":"Unknown","facts":[["phone","+447700900123"]]}')""")
        request=dict(action='new',id=1,version=import_review.snapshot(db)['version'],profile=dict(name=' '))
        with self.assertRaises(ValueError):
            import_review.decide(db,request)
        self.assertFalse(db.execute('SELECT 1 FROM contacts').fetchone())
        request['profile']=dict(name='Jo Hall',note='We met at the science fair.')
        key=import_review.decide(db,request)['contact']
        self.assertEqual(store.contact(db,key)['name'],'Jo Hall')
        self.assertEqual(dict(db.execute('SELECT kind,value FROM claims')),dict(phone='+447700900123',detail='We met at the science fair.'))
        with self.assertRaises(ValueError):
            import_review.decide(db,request)

    def test_reply_boundary_and_verification(self):
        from the_networker import mail_analysis as analysis
        message=EmailMessage()
        message['To']='Jo Hall <jo@example.org>'
        message['Subject']='Re: project'
        message.set_content('I would like to help with the robotics exhibition.\nFrom: Jo Hall <jo@example.org>\nSubject: project\nCan you help organise our exhibition?\nFrom: Someone else\nSubject: private\nOther details')
        recipients=message['To'].addresses
        data=analysis.evidence(message,recipients)
        self.assertEqual(data['quoted_reply'],'Can you help organise our exhibition?')
        self.assertNotIn('quoted_reply',analysis.evidence(message,recipients*2))
        draft=dict(kind='email_context',summary='You went to the robotics exhibition.')
        with patch.object(analysis.recaps,'predict',side_effect=[draft,{'verdict':'reject'}]):
            self.assertIsNone(analysis.predict(None,data))
        with patch.object(analysis.recaps,'predict',return_value=draft):
            self.assertIsNone(analysis.predict(None,dict(data,group=True)))
