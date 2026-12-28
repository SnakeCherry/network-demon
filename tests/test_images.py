import unittest
from pathlib import Path
from unittest.mock import patch

from network_demon import images, store


class Images(unittest.TestCase):
    @patch.object(images, 'read_image', return_value=(
        'Ann Lee\nann@example.org\n+44 12345678\nDraft for Ann', 'digest'))
    def test_review(self, read):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("INSERT INTO contacts(name) VALUES ('Ann Lee'),('Ann Lee'),('Bob')")
        result = images.stage(db, Path('card.png'))
        self.assertTrue(result['ambiguous'])
        self.assertEqual(result['candidates'], [1, 2])
        self.assertEqual(store.profile(db, 2)['images'], [])
        with self.assertRaises(ValueError):
            images.review(db, 1, 3, 'Bob')
        images.review(db, 1, 2, 'Ann Lee')
        item = store.profile(db, 2)['images'][0]
        self.assertEqual(item['emails'], ['ann@example.org'])
        self.assertEqual(item['phones'], ['+44 12345678'])
        self.assertEqual(item['sha256'], 'digest')
        self.assertFalse(db.execute('SELECT * FROM tasks').fetchall())
        images.review(db, images.stage(db, Path('shot.png'))['image'], None, None)
        with self.assertRaises(ValueError):
            images.review(db, 2, 1, 'Ann Lee')

    @patch.object(images, 'read_image', return_value=('Inbox\nAva Fox\nHello!', 'digest'))
    def test_header_and_multiple_names(self, read):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("INSERT INTO contacts(name) VALUES ('Ava Fox'),('Ava Fox'),('Tom')")
        result = images.stage(db, Path('chat.png'))
        self.assertEqual(result['suggested_name'], 'Ava Fox')
        self.assertEqual(result['candidates'], [1, 2])
        read.return_value = ('Inbox\nAva Fox\nTom', 'digest')
        result = images.stage(db, Path('chat.png'))
        self.assertIsNone(result['suggested_name'])
        self.assertEqual(result['candidates'], [1, 2, 3])
        self.assertTrue(result['ambiguous'])
