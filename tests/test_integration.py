import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from benchmarks.scenarios import scenarios
from the_networker import store
from the_networker.intent import infer, validate
from tests.test_intent import proposal


class Integration(unittest.TestCase):
    def test_persist_then_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"notes.sqlite3"
            with closing(store.connect(path)) as db:
                key = store.capture(db, "Research Jon Lee but don't reach out")
                with patch("the_networker.intent.build_opener") as opener:
                    response = opener.return_value.open.return_value.__enter__.return_value
                    data = proposal(name="Jon Lee", actions=["research", "draft"])
                    response.read.return_value = json.dumps({"choices": [{
                        "finish_reason": "stop", "message": {"content": json.dumps(data)}
                    }]})
                    store.propose(db, key, infer)
                self.assertFalse(list(store.search(db, ["Jon"])))
                store.decide(db, key, True)
            with closing(store.connect(path)) as db:
                hit, = store.search(db, ["jon", "lee"])
                self.assertTrue(store.contact(db, hit["contact"])["blocked"])
                self.assertEqual(db.execute("SELECT kind FROM tasks").fetchone()[0], "research")

    def test_adversarial_proposals(self):
        # Deliberately omit cancellation and clarification flags. No model involved.
        for note, selected, expected in scenarios():
            result = validate(note, proposal(actions=["draft", "research"]), selected)
            if expected.get("stop"):
                self.assertTrue(result["stop"], note)
                self.assertNotIn("draft", result["actions"])
            if expected.get("clarify"):
                self.assertTrue(result["clarify"], note)
