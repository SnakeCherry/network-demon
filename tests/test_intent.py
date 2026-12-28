import unittest
from network_demon.intent import validate, FIELDS


def proposal(**values):
    return {**dict.fromkeys(FIELDS, ""), "actions": ["save"], "stop": False,
            "clarify": False, **values}


class Policy(unittest.TestCase):
    def test_cancel_preserves_research(self):
        result = validate("Research Ann but don’t reach out", proposal(
            name="Ann", actions=["research", "draft"]))
        self.assertTrue(result["stop"])
        self.assertEqual(result["actions"], ["research"])

    def test_missing_or_conflicting_target(self):
        self.assertTrue(validate("Email him", proposal())["clarify"])
        self.assertTrue(validate("Email Ali", proposal(name="Ali"), "Sam")["clarify"])

    def test_reject_untrusted_data(self):
        for change in (dict(stop=1), dict(employer="HSBC"), dict(actions=["send"]),
                       dict(approved=True), dict(actions="save")):
            with self.assertRaises(ValueError):
                validate("Met Ann", proposal(**change))

    def test_spoken_correction(self):
        note = "John Lee, sorry Jon Lee. He joined Barclays."
        self.assertTrue(validate(note, proposal(name="John Lee"))["clarify"])
        self.assertFalse(validate(note, proposal(name="Jon Lee"))["clarify"])


class ModelResponse(unittest.TestCase):
    def parse(self, **choice):
        from io import StringIO
        from json import dumps
        from network_demon.intent import read_prediction
        return read_prediction(StringIO(dumps({"choices": [choice]})))

    def test_explicit_refusal(self):
        from network_demon.intent import ModelRefusal
        with self.assertRaises(ModelRefusal):
            self.parse(finish_reason="stop", message={"refusal": "declined"})
        with self.assertRaises(ModelRefusal):
            self.parse(finish_reason="content_filter")

    def test_malformed_content_is_not_a_refusal(self):
        from network_demon.intent import InvalidResponse
        for content in [None, "", "I cannot help", "{", []]:
            with self.assertRaises(InvalidResponse):
                self.parse(finish_reason="stop", message={"content": content})
        with self.assertRaises(InvalidResponse):
            self.parse(finish_reason="length", message={"content": "{}"})
