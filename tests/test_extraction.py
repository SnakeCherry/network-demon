from datetime import date
import unittest

from the_networker.pipeline import interpret
from the_networker.reminders import reminder_date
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


class Attribution(unittest.TestCase):
    def test_other_people_and_topics(self):
        text = "Devi's cousin works at Wisp. I enjoy skating. We discussed climbing."
        for hobby in ["skating", "climbing"]:
            result = interpret(text, proposal(name="Devi", employer="Wisp", interest=hobby))
            self.assertEqual(result["employer"], "")
            self.assertEqual(result["interest"], "")
            self.assertNotIn("interest", result["evidence"])

    def test_direction_and_source_of_introductions(self):
        for text in ("Paz's brother offered to introduce me to Noor.", "Paz never offered to introduce me to Noor.",
                     "I offered to introduce me to Noor. Note for Paz."):
            self.assertNotIn("introduction", interpret(text, proposal(name="Paz")))
        text = "Paz can put me in touch with Noor Hall."
        data = interpret(text, proposal(name="Paz"))
        self.assertEqual(data["introduction"]["name"], "Noor Hall")
        self.assertIn(data["introduction"]["evidence"], text)

    def test_future_changes(self):
        for move in ("leaving Cedar for Haze in May", "starting at Haze in May, leaving Cedar behind"):
            note = f"Nao is {move}."
            data = interpret(note, proposal(name="Nao", employer="Haze", former="Cedar"))
            self.assertEqual(data["transition"], dict(previous="Cedar", destination="Haze", when="May", evidence=move))
            self.assertEqual(data["employer"], "")
            self.assertEqual(data["former"], "")
        for text in ("Nao's friend is leaving Cedar for Haze in May.",
                     "Nao isn't moving from Cedar to Haze in May."):
            self.assertNotIn("transition", interpret(text, proposal(name="Nao")))

    def test_corrections_and_multiple_instructions(self):
        text = "Vik, correction, Viv. Save the contact and research the fellowship. Remind me in a month."
        data = interpret(text, proposal(name="Vik", actions=["research"]))
        self.assertEqual(data["name"], "Viv")
        self.assertEqual(data["actions"], ["save", "research", "remind"])
        self.assertTrue(data["clarify"])
        self.assertNotIn("due", data)

    def test_research_is_not_implied_by_occupation(self):
        text = "Remember Uma works in research at Fable."
        data = interpret(text, proposal(name="Uma", employer="Fable", actions=["research"]))
        self.assertEqual(data["actions"], ["save"])

    def test_save_and_research_survive_an_opt_out(self):
        text = "Save Jiro and research the prize but skip all outreach."
        data = interpret(text, proposal(name="Jiro", actions=["draft"]))
        self.assertTrue(data["stop"])
        self.assertEqual(data["actions"], ["save", "research"])
