import hashlib
import json
import unittest
from unittest.mock import Mock, patch

from benchmarks.batch8_cases import delivery
from network_demon import inbox, store, telegram
from tests.test_intent import proposal
from tests.test_interlock import initial_draft
from tests.test_telegram import media, OGG, PNG


class Worker(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.bot = Mock(id=123)
        self.bot.download.return_value = OGG

    def receive(self, event):
        return telegram.receive(self.db, self.bot, 41, event)

    def test_hold_and_retry(self):
        initial_draft(self.db)
        self.receive(media(1))
        self.assertTrue(store.held(self.db, 1))
        with patch.object(inbox.voice, 'transcribe', side_effect=OSError('private')):
            row, = inbox.drain(self.db)
        self.assertEqual(row['state'], 'failed')
        self.assertNotIn('private', str(row))
        inbox.decide(self.db, 1, True)
        with patch.object(inbox.voice, 'transcribe', return_value='Stop messaging Pio.'):
            row, = inbox.drain(self.db, capture_only=True)
        self.assertEqual(row['state'], 'captured')
        with patch.object(inbox.intake, 'interpret', side_effect=ValueError('model')):
            inbox.drain(self.db)
        inbox.decide(self.db, 1, True)
        store.propose(self.db, row['note'], lambda *_: proposal(name='Pio', stop=True))
        with patch.object(inbox.intake, 'interpret') as predict:
            inbox.drain(self.db)
            predict.assert_not_called()
        self.assertEqual(self.db.execute('SELECT count(*) FROM notes').fetchone()[0], 2)
        self.assertTrue(store.held(self.db, 1))

    def test_reply_before_parent(self):
        self.bot.download.return_value = PNG
        photo = media(8, 'document', 7)
        photo['message']['document']['mime_type'] = 'image/png'
        self.receive(photo)
        with patch.object(inbox.images, 'read_image', return_value=('Kim', hashlib.sha256(PNG).hexdigest())):
            inbox.drain(self.db)
        self.receive(delivery(5))
        inbox.drain(self.db, capture_only=True)
        def evidence():
            return json.loads(self.db.execute('SELECT data FROM images').fetchone()[0])
        self.assertNotIn('source_note', evidence())
        self.receive(delivery(7))
        inbox.drain(self.db, capture_only=True)
        self.assertEqual(evidence()['source_note'], 2)

    def test_delayed_note_and_racing_writer(self):
        event = delivery(1)
        self.receive(event)
        stale = self.db.execute('SELECT * FROM tg_inbox').fetchone()
        inbox.process(self.db, stale, capture_only=True)
        with self.assertRaises(ValueError):
            inbox.process(self.db, stale, capture_only=True)
        rows = self.db.execute("SELECT unixepoch(created) FROM notes").fetchall()
        self.assertEqual([row[0] for row in rows], [event['message']['date']])

    def test_repeated_media_requires_review(self):
        self.receive(media(1))
        self.receive(media(2))
        with patch.object(inbox.voice, 'transcribe', return_value='Hi') as transcribe:
            inbox.drain(self.db, capture_only=True)
            transcribe.assert_called_once()
        inbox.decide(self.db, 2, False)
        self.assertEqual(self.db.execute('SELECT count(*) FROM notes').fetchone()[0], 1)
