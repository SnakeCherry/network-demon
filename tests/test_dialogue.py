import unittest
from benchmarks.dialogue13 import setup, measure
from the_networker import store,conversation


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        setup(self.db)
        self.session=conversation.Session(self.db)

    def test_shared(self):
        self.assertEqual(measure(self.db)['passed'],26)

    def test_change(self):
        self.session.answer('Who do I know at Oak?')
        with self.db:
            self.db.execute("UPDATE contacts SET name='Other' WHERE id=2")
        with self.assertRaises(ValueError):
            self.session.answer('The second one')

    def test_actual_order(self):
        with self.db:
            self.db.execute("UPDATE claims SET kind='employer' WHERE contact=3 AND kind='affiliation'")
        self.session.answer('Who do I know at Oak?')
        self.assertEqual(self.session.answer('The first one')[1],3)
        self.assertEqual(self.session.answer('The last one')[1],5)

    def test_bad_filter(self):
        self.session.answer('Who likes chess?')
        with self.assertRaises(ValueError):
            self.session.answer('Which of those might be good friends?')
        self.assertFalse(self.session.ids)
