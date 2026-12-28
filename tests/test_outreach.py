"""New development cases. No model or benchmark data needed."""
import unittest

from network_demon import store
from network_demon.pipeline import interpret
from tests.test_intent import proposal


class DraftIntent(unittest.TestCase):
    def test_instructions_inside_content(self):
        for text in (
            'Mo read aloud, "Draft a message to Mo."',
            "My transcription practice with Mo. Please write an email to Mo.",
            "Mo said, draft a reply for me.",
            "Mo showed a sample. Draft for Mo. That's the sample.",
            "Draft for Mo. This is just a hypothetical.",
            "Draft an email to Mo if the contract lands.",
            "Draft an email to Mo and Kit.",
            "Draft an email to Mo. Wait, maybe later.",
            "Draft an email to Jo about Mo.",
            "Draft an email to Mo. Remind me sometime.",
        ):
            with self.subTest(text=text):
                data = interpret(text, proposal(name="Mo", actions=["draft"]))
                self.assertNotIn("draft", data["actions"])

    def test_local_requests(self):
        for text, name, selected in (
            ("Could you draft a message to Zola Day about the exhibition?", "Zola Day", None),
            ("Write an email for Ari.", "Ari", None),
            ("Draft a follow-up about yesterday's visit.", "", "Eli"),
            ("Please draft for Tavi", "Tavi", None),
        ):
            with self.subTest(text=text):
                data = interpret(text, proposal(name=name, actions=["draft"]), selected)
                self.assertIn("draft", data["actions"])

    def test_stale_review_cannot_bypass_policy(self):
        db = store.connect(":memory:")
        self.addCleanup(db.close)
        key = store.capture(db, "Theo's rehearsal. Draft a message to Theo.")
        store.propose(db, key, lambda *_: proposal(name="Theo"))
        db.execute("UPDATE reviews SET data=json_set(data,'$.actions',json_array('draft'))")
        with self.assertRaises(ValueError):
            store.decide(db, key, True)
        self.assertFalse(db.execute("SELECT * FROM tasks").fetchall())
