from datetime import date
import unittest

from network_demon.pipeline import interpret
from network_demon.reminders import reminder_date
from tests.test_intent import proposal


class Dates(unittest.TestCase):
    def test_relative_dates(self):
        day = date(2028, 2, 28)
        for text, expected in (("today", "2028-02-28"), ("in one day", "2028-02-29"),
                               ("the day after tomorrow", "2028-03-01"),
                               ("in 2 weeks", "2028-03-13"), ("next Monday", "2028-03-06")):
            self.assertEqual(reminder_date(text, day).isoformat(), expected)
        self.assertIsNone(reminder_date("soon", day))

    def test_partial_date_and_implicit_target(self):
        note = "Remind me the day after tomorrow to thank Miro Snow."
        data = interpret(note, proposal(actions=["remind"], reminder="tomorrow"), captured=date(2027, 3, 31))
        self.assertEqual(data["due"], "2027-04-02")
        self.assertEqual(data["name"], "Miro Snow")
        self.assertFalse(data["clarify"])
        self.assertEqual(note[slice(*data["evidence"]["reminder"])], "the day after tomorrow")

    def test_conflicting_or_unrelated_dates_do_not_schedule(self):
        for note in ("Remind me tomorrow or in a week.", "Set a reminder for maybe tomorrow.",
                     "Remind me about the tour. It opens tomorrow.", "Remind me if it rains tomorrow.",
                     "Remind me tomorrow. Remind me next Friday."):
            data = interpret(note, proposal(actions=["remind"]), selected="Miro")
            self.assertTrue(data["clarify"])
            self.assertNotIn("due", data)
