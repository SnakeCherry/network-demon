import base64
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from benchmarks.batch8_baseline import setup
from network_demon import inbox, mobile, store


class Mobile(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name)/'transfer.json'
        self.db = store.connect(self.file.with_suffix('.db'))
        self.addCleanup(self.db.close)

    def load(self, items):
        self.file.write_text(json.dumps(dict(format='nd-outbox-1', items=items)))
        return mobile.receive(self.db, self.file)

    def item(self, data='A new note', kind='text'):
        return dict(id=str(uuid.uuid4()), sent=1700000000, data=data, kind=kind)

    def test_restart(self):
        items = [self.item()] + [self.item(base64.b64encode(data).decode(), kind)
                                  for data,kind in [(b'OggSa','voice'),(b'\xff\xd8\xffb','image')]]
        self.assertEqual(self.load(items)['queued'],3)
        self.db.close()
        self.db = store.connect(self.file.with_suffix('.db'))
        self.addCleanup(self.db.close)
        self.assertEqual(self.load(items)['repeated'],3)
        self.assertEqual([r[0] for r in self.db.execute('SELECT payload FROM tg_inbox ORDER BY id')],
                         [None,b'OggSa',b'\xff\xd8\xffb'])

    def test_atomic(self):
        item = self.item()
        for bad in [dict(item,data='different'),self.item('oops','voice'),self.item(' ')]:
            with self.assertRaises(ValueError):
                self.load([item,bad])
            self.assertEqual(self.db.execute('SELECT count(*) FROM tg_inbox').fetchone()[0],0)

    def test_text(self):
        self.load([self.item()])
        inbox.drain(self.db, capture_only=True)
        self.assertEqual(self.db.execute('SELECT body FROM notes').fetchone()[0], 'A new note')
        self.assertFalse(mobile.snapshot(self.db)['people'])

    def test_snapshot(self):
        setup(self.db)
        store.capture(self.db,'Secret pending')
        mobile.export(self.db,self.file)
        self.assertNotIn('Secret pending',self.file.read_text())
        self.assertEqual(len(json.loads(self.file.read_text())['people']),4)
        with self.assertRaises(FileExistsError):
            mobile.export(self.db,self.file)
