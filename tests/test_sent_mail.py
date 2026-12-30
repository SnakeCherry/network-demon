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
