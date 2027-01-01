import unittest
from the_networker import whatsapp
from tests import test_phase16


class ImportedDialogue(unittest.TestCase):
    day='2026-10-29'

    def test_continuation_keeps_sender_and_source_line(self):
        raw=test_phase16.Chats().chat(
            '[10/29/26, 9:59:07 AM] Jo: I work at\nMaple Works.\n'
            '[10/29/26, 9:59:08 AM] Me: I love\nphotography.')
        _,messages=whatsapp.parse(raw)
        facts=whatsapp.whole_chat(messages,[])
        self.assertEqual(facts['employer','Maple Works'],(self.day,6,'accepted'))
        self.assertNotIn(('likes','photography'),facts)

    def test_retraction_applies_to_work_and_topics(self):
        facts=whatsapp.whole_chat([(self.day,1,'I work at Finance'),(self.day,2,'Oops wrong chat')],[])
        self.assertFalse(facts)

    def test_plan_with_time_then_short_reply(self):
        sent=[(self.day,1,'Fancy coffee tomorrow?'),(self.day,2,'At 3pm?')]
        facts=whatsapp.whole_chat([(self.day,3,'Sounds good to me!')],sent)
        self.assertEqual(facts['shared_plan','coffee'],(self.day,3,'pending'))
        self.assertNotIn(('experience','coffee'),facts)
        for change in ('Sorry, cancel that','Did you finish the report?','Maybe dinner instead?'):
            with self.subTest(change=change):
                facts=whatsapp.whole_chat([(self.day,3,'Yes')],[sent[0],(self.day,2,change)])
                self.assertNotIn(('shared_plan','coffee'),facts)

    def test_cancelled_agreement(self):
        facts=whatsapp.whole_chat([(self.day,2,'Yes!'),(self.day,3,'Sorry, I have to cancel')],
                                   [(self.day,1,'Dinner tonight?')])
        self.assertNotIn(('shared_plan','dinner'),facts)
