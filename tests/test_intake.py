import json
import subprocess
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from the_networker import intake, store
from tests.test_intent import proposal


class Intake(unittest.TestCase):
    def test_worker_order_and_image_isolation(self):
        events = []

        @contextmanager
        def worker(model, projector=None):
            events.append(('start', model))
            try:
                yield model
            finally:
                events.append(('stop', model))

        db = store.connect(':memory:')
        self.addCleanup(db.close)
        note = store.capture(db, 'Ann likes tennis.')
        with patch.object(intake, 'worker', worker), patch.object(
                intake, 'vision', return_value=('Ann\nDraft for Ann', 'digest', 'card')), patch.object(
                intake, 'complete', return_value=proposal(name='Ann', interest='tennis')) as predict:
            records = intake.attachments(db, note, [Path('one.png'), Path('two.png')], Path('projector'))
            data = intake.interpret(db, note)
        self.assertEqual(events, [('start', intake.VISION), ('stop', intake.VISION),
                                  ('start', intake.TEXT), ('stop', intake.TEXT)])
        self.assertNotIn('Draft for Ann', json.dumps(predict.call_args.args[1]))
        self.assertEqual(records[1]['source_note'], note)
        self.assertEqual(data['actions'], ['save'])
        store.decide(db, note, True)
        self.assertEqual(store.profile(db, 1)['images'], [])

    def test_failed_request_reaps_process(self):
        with patch.object(intake.subprocess, 'Popen') as start, patch.object(
                intake, 'PrivateConnection') as connection:
            proc = start.return_value
            proc.poll.return_value = None
            proc.wait.side_effect = [subprocess.TimeoutExpired('server', 10), 0]
            connection.return_value.getresponse.return_value.status = 200
            with self.assertRaisesRegex(ValueError, 'failed'):
                with intake.worker(Path(__file__)):
                    raise ValueError('failed')
            proc.terminate.assert_called_once()
            proc.kill.assert_called_once()
            self.assertEqual(proc.wait.call_count, 2)

    def test_no_worker_on_absent_model(self):
        with self.assertRaises(ValueError), intake.worker(Path('absent.gguf')):
            self.fail()
