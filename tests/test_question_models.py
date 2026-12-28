import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing

from benchmarks.batch7 import skills
from benchmarks.batch12 import fixture, CASES
from network_demon import conversation, store, semantic, graph, identity


class QuestionModels(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def test_no_model(self):
        fixture(self.db)
        with patch.object(semantic,'encoder',side_effect=AssertionError('Unexpected encoder call')):
            for question in [c[0] for c in CASES]+['Who is Ada?', 'Who worked at Oak?',
                    'How do Ada and Bea know each other?', 'Who can introduce me to Ada?',
                    'Who can help with robotics?']:
                trace = {}
                conversation.answer(self.db,question,related=True,trace=trace)
                self.assertEqual(trace['models'],[],question)
            trace = {}
            conversation.answer(self.db,'Who can help with a new topic?',trace=trace)
            self.assertFalse(trace['models'])

    def test_actual_use_including_no_hit(self):
        skills(self.db)
        trace = {}
        with patch.object(semantic,'similarity',side_effect=lambda topic,values:[0]*len(values)) as score:
            result,_ = conversation.answer(self.db,'Who can help with ML?',trace=trace)
            self.assertIn('machine learning',result)
            self.assertEqual(trace['route'],'unique initials')
            score.assert_not_called()
            conversation.answer(self.db,'Who can help with a new topic?',trace=trace,related=True)
            self.assertEqual(trace['models'],['MiniLM'])
            score.assert_called_once()
            conversation.answer(self.db,'Who is PersonA?',trace=trace)
            self.assertEqual(trace['models'],[])

    def test_cache_changes(self):
        with tempfile.TemporaryDirectory() as folder, closing(store.connect(Path(folder)/'demo.db')) as db:
            fixture(db)
            session = conversation.Session(db)
            q = 'How are Ada and Bea connected?'
            with patch.object(graph,'build',wraps=graph.build) as build:
                before = session.answer(q)[0]
                self.assertEqual(session.answer(q)[0],before)
                self.assertEqual(build.call_count,1)
                identity.correct(db,1,'former','Oak','Birch')
                self.assertNotIn('Oak (company)',session.answer(q)[0])
                self.assertEqual(build.call_count,2)
                with closing(store.connect(Path(folder)/'demo.db')) as other:
                    with other:
                        other.execute('UPDATE contacts SET blocked=1 WHERE id=1')
                self.assertIn('blocked',session.answer(q)[0])
                self.assertEqual(build.call_count,3)
                db.execute('UPDATE contacts SET blocked=0 WHERE id=1')
                self.assertNotIn('blocked',session.answer(q)[0])
                db.rollback()
                self.assertIn('blocked',session.answer(q)[0])
