import tempfile
import unittest
from datetime import date
from pathlib import Path

from network_demon import store, watch


class Watch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'ledger'
        self.db = self.open_db()
        self.db.executescript("""
            INSERT INTO contacts(name) VALUES ('Ann');
            INSERT INTO notes(contact,body,created) VALUES (1,'Golf','2026-01-01 12:00');
            INSERT INTO reviews VALUES (1,'{"due":"2026-01-03","interest":"golf"}','accepted');
            INSERT INTO tasks(note,kind) VALUES (1,'remind');
        """)
        self.output = []

    def open_db(self):
        db = store.connect(self.path)
        self.addCleanup(db.close)
        return db

    def poll(self, day, days=90):
        self.output.clear()
        watch.poll(self.db, date(2026, 1, day), days, self.output.append)
        return [item['kind'] for item in self.output]

    def test_sleep_restart_dismiss(self):
        self.assertEqual(self.poll(2), [])
        self.assertEqual(self.poll(5), ['reminder'])
        self.db.close()
        self.db = self.open_db()
        self.assertEqual(self.poll(5), [])
        watch.retire(self.db, 1, 'dismissed')
        self.assertEqual(self.poll(6), [])

    def test_cancel_and_topics(self):
        watch.retire(self.db, 1, 'cancelled')
        self.assertEqual(self.poll(5, 1), ['reconnect'])
        self.assertEqual(self.output[0]['topics']['interest']['note'], 1)
        store.capture(self.db, 'Check opt out')
        self.assertEqual(self.poll(6, 1), [])

    def test_blocked(self):
        with self.db:
            self.db.execute('UPDATE contacts SET blocked=1')
        self.assertEqual(self.poll(5, 1), [])
