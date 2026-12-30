import unittest

from benchmarks.batch7 import skills
from the_networker import semantic, store


class Related(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        skills(self.db)

    def test_literal_needs_no_model(self):
        people = semantic.find(self.db, 'Who can help with robotics?', self.fail)
        self.assertEqual([p['id'] for p in people], [6])
        self.assertEqual(people[0]['entries'][0]['match'], 'literal')

    def test_abstention_and_exclusions(self):
        def score(topic, values):
            self.assertNotIn('photography', values)
            self.assertNotIn('JavaScript', values)
            return [.3]*len(values)
        self.assertFalse(semantic.find(self.db, 'Who can help with Java?', score))

    def test_block_and_hold(self):
        self.db.execute('UPDATE contacts SET blocked=1 WHERE id=2')
        store.capture(self.db, 'Wait', 1)
        def score(topic, values):
            self.assertNotIn('computer vision', values)
            self.assertNotIn('natural language processing', values)
            return [.8 if v == 'machine learning' else .2 for v in values]
        people = semantic.find(self.db, 'Who can help me with predictive modelling?', score)
        self.assertEqual(people[0]['id'], 7)
        self.assertEqual(people[0]['entries'][0]['match'], 'related')

    def test_no_expansion_of_employers(self):
        self.assertEqual(semantic.find(self.db, 'Who worked at NLP?', self.fail), [])

    def test_unique_or_ambiguous_initials(self):
        from benchmarks.batch7 import save
        self.assertEqual(semantic.find(self.db, 'Who can help with CV?', self.fail)[0]['id'], 2)
        save(self.db, 'Joe specialises in corporate valuation.', 'Joe')
        self.assertEqual(semantic.find(self.db, 'Who can help with CV?', self.fail), [])
