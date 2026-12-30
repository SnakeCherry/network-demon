"""Database lifecycle and hostile prediction tests for the draft interlock."""
import unittest
from contextlib import closing
from itertools import product
from uuid import uuid4

from the_networker import store
from tests.test_intent import proposal


def initial_draft(db):
    key = store.capture(db, "Draft for Pio")
    store.propose(db, key, lambda *_: proposal(name="Pio", actions=["draft"]))
    store.decide(db, key, True)


class Interlock(unittest.TestCase):
    def test_upgrade_and_two_sessions(self):
        # Named in-memory SQLite database. Keep the first connection alive during reopen.
        name = f"file:{uuid4()}?mode=memory&cache=shared"
        with closing(store.connect(name, uri=True)):
            with closing(store.connect(name, uri=True)) as writer:
                initial_draft(writer)
                writer.execute("PRAGMA user_version=0")
            with closing(store.connect(name, uri=True)) as reader:
                self.assertTrue(store.held(reader, 1))
                store.resume_draft(reader, 1, 1)
            with closing(store.connect(name, uri=True)) as writer, closing(store.connect(name, uri=True)) as reader:
                self.assertFalse(store.held(reader, 1))
                store.capture(writer, "Capture from another process.", 1)
                with self.assertRaises(ValueError):
                    store.resume_draft(reader, 1, 1)
                self.assertTrue(store.held(reader, 1))

    def test_no_model_flag_combination_can_restore_an_existing_draft(self):
        for action, stop, clarify, accept in product(
                ["save", "research", "remind", "draft", "search"], [True, False], [True, False], [True, False]):
            with self.subTest(action=action, stop=stop, clarify=clarify, accept=accept):
                with closing(store.connect(":memory:")) as db:
                    initial_draft(db)
                    key = store.capture(db, "A new detail for Pio.", 1)
                    store.propose(db, key, lambda *_: proposal(actions=[action], stop=stop, clarify=clarify))
                    try:
                        store.decide(db, key, accept)
                    except ValueError:
                        self.assertTrue(accept)
                    self.assertIn(db.execute("SELECT state FROM tasks WHERE id=1").fetchone()[0],
                                  ("cancelled", "paused"))
                    self.assertNotIn("preview", store.brief(db, 1))
