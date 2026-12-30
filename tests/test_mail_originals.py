import json
import mailbox
import tempfile
from email.message import EmailMessage
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from the_networker import importer, mobile, network_search, sent_mail, store


class OriginalMail(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'mbox'
        mock=patch('the_networker.mail_analysis.analyse',side_effect=lambda jobs:{key:None for key in jobs})
        mock.start()
        self.addCleanup(mock.stop)

    def send(self,body,to='Jo Hall <jo@example.org>',subject='Workshop',html=False):
        message=EmailMessage()
        message['From']='me@example.org'
        message['To']=to
        message['Date']='Mon, 7 Dec 2026 10:00:00 +0000'
        message['Subject']=subject
        message.set_content(body,subtype='html' if html else 'plain')
        message.add_attachment('private attachment',filename='example.txt')
        box=mailbox.mbox(self.path)
        message['Message-ID']=f'<{len(box)}@example.org>'
        box.add(message)
        box.close()

    def ask(self,text):
        return network_search.search(self.db,network_search.intent(text))['rows']

    def test_direct_and_quoted(self):
        self.send('Thanks for your help. '+'Long message. '*180+'Solar\ngliders!\n__________\n'
                  'From: HALL, JO <jo@example.org>\nSubject: test\nI suggest red balloons.\n'
                  'From: Third <other@example.org>\nSubject: old\nTry the silver airplane.')
        sent_mail.run(self.db,self.path)
        self.assertFalse(self.ask('Search emails for solar'))
        for expected in (1,0):
            result=sent_mail.run(self.db,self.path,True)
            self.assertEqual(result['counts']['originals_saved'],expected)
        for q in ['Search original emails for "solar gliders"','Who did I email about solar gliders?',
                  'What did I email Jo Hall about solar gliders?', 'Who have I discussed solar gliders with?']:
            hit=self.ask(q)[0]['hits'][0]
            self.assertEqual(hit['speaker'],'You')
            self.assertIn('Solar gliders',hit['text'])
        self.assertEqual(self.ask('What did Jo Hall say about balloons?')[0]['hits'][0]['speaker'],'Jo Hall')
        self.assertFalse(self.ask('Who did I email about balloons?'))
        self.assertFalse(self.ask('What did Jo Hall say about silver?'))
        self.assertTrue(self.ask('Search emails for silver'))
        self.assertFalse(self.ask('Search emails for "gliders solar"'))
        self.assertFalse(self.ask('Search emails for private attachment'))
        self.assertFalse(self.ask('Search WhatsApp for solar'))
        self.assertNotIn('gliders',json.dumps(mobile.snapshot(self.db)))
        self.assertNotIn('gliders',self.db.execute('SELECT data FROM contact_imports').fetchone()[0])

    def test_group_and_pending(self):
        self.send('<p>Design feedback</p><blockquote>hidden quartz</blockquote>',
                  'Jo Hall <jo@example.org>, Pat Lee <pat@example.org>','Festival',True)
        self.send('Ceramic wheels','unknown@example.org')
        sent_mail.run(self.db,self.path,True)
        self.assertEqual(len(self.ask('Search emails for festival')),2)
        self.assertFalse(self.ask('Who mentioned quartz?'))
        self.assertFalse(self.ask('Who did I email about quartz?'))
        self.assertEqual(len(self.ask('Search emails for quartz')),2)
        self.assertFalse(self.ask('Search emails for ceramic'))
        receipt,=list(importer.pending(self.db))
        importer.resolve(self.db,receipt['id'],target=1)
        self.assertEqual(self.ask('Search emails for ceramic')[0]['id'],1)
