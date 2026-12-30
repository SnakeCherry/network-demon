import unittest
from pathlib import Path
from unittest.mock import patch

from the_networker import conversation, store, voice
from tests.test_intent import proposal


class Questions(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        for name in ('Kim', 'Robin'):
            key = store.capture(self.db, f'Met {name} at lunch. {name} works at Oak. They like jazz.')
            store.propose(self.db, key, lambda *_: proposal(name=name, employer='Oak', interest='jazz'))
            store.decide(self.db, key, True)

    def test_questions(self):
        for question in ('Do Kim and Robin know each other?', 'How do Kim and Robin know each other?', 'How are Kim and Robin connected?',
                         'Do I know anyone linked to Kim?', 'Who is connected to Kim?',
                         'Who might know Kim?', 'Who does Kim know?'):
            answer, _ = conversation.answer(self.db, question)
            self.assertIn('Oak', answer, question)
            self.assertIn('Possible link', answer)
        self.assertEqual(self.db.execute('SELECT count(*) FROM notes').fetchone()[0], 2)

    def test_context(self):
        result, previous = conversation.answer(self.db, 'Tell me about Kim.')
        self.assertEqual(previous, 1)
        self.assertIn('jazz', conversation.answer(self.db, 'What does she like?', previous)[0])
        self.assertIn('lunch', conversation.answer(self.db, 'How did I meet Kim?')[0])
        self.assertIn('Oak', conversation.answer(self.db, 'Where has Kim worked?')[0])
        for question in ('Who is interested in jazz?', 'Do I know anyone who likes jazz?'):
            answer, previous = conversation.answer(self.db, question)
            self.assertIn('Robin', answer)
            self.assertIsNone(previous)
        with self.assertRaises(ValueError):
            conversation.answer(self.db, 'What does she like?', previous)

    def test_record_bounded_private_audio(self):
        with patch.object(voice.subprocess, 'run') as run, patch.object(voice, 'transcribe', return_value='Hi'):
            self.assertEqual(voice.record(8, Path(__file__), 2), 'Hi')
            args = run.call_args.args[0]
            self.assertEqual(args[args.index('-i')+1], ':2')
            self.assertEqual(args[args.index('-t')+1], '8')
            self.assertFalse(args[-1].parent.exists())
            with self.assertRaises(ValueError):
                voice.record(0, Path(__file__))
            run.assert_called_once()
