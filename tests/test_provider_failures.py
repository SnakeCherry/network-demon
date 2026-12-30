"""Simulate local transaction failures and lost responses without a transport."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from the_networker import previews, store
from tests.test_interlock import initial_draft


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'ledger'
        self.db = self.connect()
        initial_draft(self.db)
        self.key = previews.prepare(self.db, 1, 'gmail', 'pio@example.org', 'Hello')['preview']

    def connect(self):
        db = store.connect(self.path)
        self.addCleanup(db.close)
        return db

    def test_lost_result_after_commit(self):
        for decision in ('simulate', 'uncertain'):
            with self.subTest(decision):
                if decision == 'uncertain':
                    initial_draft_for_existing(self.db)
                    self.key = previews.prepare(self.db, 2, 'gmail', 'pio@example.org', 'Hi')['preview']
                previews.decide(self.db, self.key, decision)  # discard response
                with self.assertRaises(ValueError):
                    previews.decide(self.connect(), self.key, 'simulate')

    def test_failed_state_write_rolls_back_local_simulation(self):
        self.db.execute("""CREATE TEMP TRIGGER fail BEFORE UPDATE ON tasks
                           BEGIN SELECT RAISE(ABORT, 'write failed'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            previews.decide(self.db, self.key, 'simulate')
        self.assertEqual(self.connect().execute('SELECT state FROM previews').fetchone()[0], 'ready')
        self.assertEqual(self.db.execute('SELECT state FROM tasks').fetchone()[0], 'pending')

    def test_cancel_in_other_session(self):
        previews.decide(self.connect(), self.key, 'cancel')
        with self.assertRaises(ValueError):
            previews.decide(self.db, self.key, 'simulate')


def initial_draft_for_existing(db):
    from tests.test_intent import proposal
    key = store.capture(db, 'Draft a reply.', 1)
    store.propose(db, key, lambda *_: proposal(actions=['draft']))
    store.decide(db, key, True)
