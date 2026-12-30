import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from the_networker import store, network_search, whatsapp, originals
from tests import test_phase16


class OriginalSearch(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        source=patch.object(originals,'SOURCE',self.root/'empty')
        source.start()
        self.addCleanup(source.stop)
        self.db=store.connect(self.root/'test.db')
        self.addCleanup(self.db.close)
        self.raw=test_phase16.Chats().chat('[10/29/26, 9:59:07 AM] Jo: My project involves\na solar glider\n[10/29/26, 9:59:08 AM] Me: Try a red balloon.')
        path=self.root/'test.zip'
        path.write_bytes(self.raw)
        whatsapp.stage_batch(self.db,[path],'')
        originals.retain(self.db,self.raw)

    def ask(self,q):
        return network_search.search(self.db,network_search.intent(q))

    def test_search(self):
        from the_networker import importer
        self.assertEqual(self.ask('Search WhatsApp for glider')['rows'],[])
        importer.resolve(self.db,1)
        row,=self.ask('What did Jo say about solar gliders?')['rows']
        self.assertEqual(row['hits'][0]['speaker'],'Jo')
        self.assertIn('Line 6',row['hits'][0]['ref'])
        self.assertFalse(self.ask('Who mentioned balloon?')['rows'])
        self.assertEqual(self.ask('Search WhatsApp for "red balloon"')['rows'][0]['hits'][0]['speaker'],'You')
        self.assertFalse(self.ask('Search WhatsApp for "balloon red"')['rows'])
        self.assertFalse(self.ask('Search WhatsApp for art')['rows'])
        originals.retain(self.db,self.raw)
        files=list(originals.folder(self.db).glob('*.zip'))
        self.assertEqual(len(files),1)
        files[0].write_bytes(b'changed')
        self.assertIn('unavailable',self.ask('Who mentioned glider?')['answer'])
        self.assertFalse(self.ask('Who mentioned glider?')['rows'])
