import unittest
from unittest.mock import Mock

from benchmarks.batch8_cases import delivery
from network_demon import store, telegram

OGG = b'OggS' + bytes(24) + b'OpusHead'
PNG = b'\x89PNG\r\n\x1a\n' + bytes(16)


def media(i, kind='voice', parent=None):
    event = delivery(i)
    msg = event['message']
    del msg['text']
    msg[kind] = dict(file_id=str(i))
    if parent:
        msg['reply_to_message'] = delivery(parent)['message']
    return event


class Inbox(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.bot = Mock(id=99)
        self.bot.download.return_value = OGG

    def receive(self, event):
        return telegram.receive(self.db, self.bot, 41, event, now=100)

    def test_wrong_user_group_forward(self):
        for key, value in [('from', {'id':32, 'is_bot':False}), ('chat', {'id':41,'type':'group'}),
                           ('via_bot', {'id':1}), ('forward_origin', {'type':'hidden_user'})]:
            event = media(1)
            event['message'][key] = value
            self.assertEqual(self.receive(event), 'ignored')
        self.bot.download.assert_not_called()
        self.assertFalse(self.db.execute('SELECT * FROM tg_inbox').fetchall())

    def test_partial_download_restart_and_replay(self):
        event = media(3)
        self.bot.download.side_effect = [telegram.Unavailable(), OGG, OGG]
        with self.assertRaises(telegram.Unavailable):
            self.receive(event)
        self.assertTrue(store.held(self.db, 1))
        self.assertEqual(telegram.offset(self.db, 99, 100), 0)
        self.assertEqual(self.receive(event), 'queued')
        self.assertEqual(telegram.offset(self.db, 99, 100), 4)
        self.assertEqual(self.receive(event), 'replay')
        event['update_id'] = 8
        self.assertEqual(self.receive(event), 'replay')
        self.assertEqual(self.bot.download.call_count, 2)
        self.assertEqual(telegram.offset(self.db, 99, 100+telegram.WEEK), 0)
        self.assertEqual(self.receive(media(9)), 'duplicate')

    def test_largest_photo_and_size(self):
        event = media(4, 'photo', 1)
        event['message']['photo'] = [dict(file_id=str(i), width=i, height=i) for i in (5,10,3)]
        self.bot.download.return_value = PNG
        self.receive(event)
        self.bot.download.assert_called_once_with('10')
        self.assertEqual(self.db.execute('SELECT reply FROM tg_inbox').fetchone()[0], 1)
        oversized = media(5)
        oversized['message']['voice']['file_size'] = telegram.LIMIT+1
        self.assertEqual(self.receive(oversized), 'unsupported')
        self.assertEqual(self.bot.download.call_count, 1)

    def test_token_not_in_error(self):
        with self.assertRaises(ValueError):
            telegram.Bot('secret')
        with self.assertRaises(ValueError):
            telegram.Bot('123:token').request('sendMessage')
