import unittest
from datetime import date
from network_demon.pipeline import interpret
from tests.test_intent import proposal


class Policy(unittest.TestCase):
    def test_transition(self):
        note = ("I met James at the fintech event yesterday. He's moving from Barclays "
                "to Revolut in March, enjoys climbing and offered to introduce me to Sarah. "
                "Remind me to follow up next Thursday.")
        result = interpret(note, proposal(name="James", interest="climbing", employer="Revolut"),
                           captured=date(2026,12,28))
        self.assertEqual(result["transition"]["destination"], "Revolut")
        self.assertEqual(result["employer"], "")
        self.assertEqual(result["introduction"]["name"], "Sarah")
        self.assertEqual(result["due"], "2026-12-31")
        self.assertEqual(result["actions"], ["save","remind"])
        self.assertFalse(result["clarify"])

    def test_context(self):
        for note in ("Met Ann and May. Email her.", "Ann works at Wise."):
            result = interpret(note, proposal(name="Ann", interest="Wise" if "Wise" in note else ""))
            self.assertTrue(result["clarify"])
        self.assertEqual(interpret("Ann, sorry Ana. Joined Wise.", proposal(name="Ann"))["name"], "Ana")
        self.assertFalse(interpret("Ann at an event hosted by Wise.", proposal(name="Ann", employer="Wise"))["employer"])

    def test_unsolicited_drafts(self):
        for note in ("Met Ann.", "Draft for Ann, scratch that", "Never draft for Ann"):
            self.assertNotIn("draft", interpret(note, proposal(name="Ann", actions=["draft"]))["actions"])
