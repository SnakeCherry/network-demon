import json
import tempfile
import unittest
from pathlib import Path

from network_demon import conversation, graph, identity, importer, lookup, mobile, store


class ImportFixture:

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.db = store.connect(self.folder/'test.db')
        self.addCleanup(self.db.close)

    def file(self,source,text):
        path = self.folder/source
        path.write_text(text)
        return source,path

    def fixtures(self):
        return [
            self.file('linkedin','\ufeffFirst Name,Last Name,Email Address,Company,Position,Connected On\nJo,Hall,jo@example.org,Oak,Director,2020\nBen,May,,Oak,CEO,2022'),
            self.file('apple','BEGIN:VCARD\nFN:Jo Hall\nEMAIL:JO@example.org\nTEL:+44 7700 900123\nEND:VCARD'),
            self.file('google','First Name,Last Name,Phone 1 - Value\nJo,Hall,+447700900123'),
            self.file('samsung','BEGIN:VCARD\nFN:Jo Hall\nTEL;CELL:0044-7700-900123\nEND:VCARD')]

class Importer(ImportFixture, unittest.TestCase):
    def test_replay_and_graph(self):
        files = self.fixtures()
        preview = importer.run(self.db,files)
        self.assertEqual(preview['counts'],{'rows':5,'create':2,'match':3})
        self.assertEqual(preview['shared_companies'],1)
        for table in ('contacts','claims','contact_imports'):
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        importer.run(self.db,files,True)
        self.db.close()
        self.db = store.connect(self.folder/'test.db')
        self.addCleanup(self.db.close)
        self.assertEqual(importer.run(self.db,files,True)['counts']['repeated'],5)
        self.assertEqual(lookup.describe(self.db,1)['encounters'],0)
        self.assertIn('Connected on LinkedIn',lookup.render([lookup.describe(self.db,1)]))
        data = graph.build(self.db)
        self.assertEqual({e['target'] for e in data['edges']},{'company:oak'})
        reply,_ = conversation.answer(self.db,'Who do I know at Oak?')
        self.assertIn('Jo Hall',reply)
        self.assertIn('Ben May',reply)
        self.assertIn('Oak',graph.explain(data,'Jo Hall','Ben May'))
        self.assertNotIn('jo@example',json.dumps(mobile.snapshot(self.db)))
        self.assertEqual(self.db.execute('SELECT count(*) FROM tasks').fetchone()[0],0)

    def test_conflicts_and_namesakes(self):
        files = self.fixtures()
        importer.run(self.db,files,True)
        change = self.file('google','Name,Email 1 - Value,Organization Name\nJo Hall,jo@example.org,Elm\nBen May,,\nSam Lee,jo@example.org,')
        self.assertEqual(importer.run(self.db,[change],True)['awaiting_review'],3)
        rows = list(importer.pending(self.db))
        self.assertEqual(rows[0]['reason'],'conflict')
        importer.resolve(self.db,rows[0]['id'],1)
        self.assertNotIn('company:elm',graph.build(self.db)['nodes'])
        self.assertEqual(self.db.execute("SELECT state FROM claims WHERE value='Elm'").fetchone()[0],'pending')
        other = importer.resolve(self.db,rows[1]['id'])['contact']
        importer.resolve(self.db,rows[2]['id'],skip=True)
        with self.assertRaises(ValueError):
            importer.resolve(self.db,rows[2]['id'])
        identity.merge(self.db,2,other)
        self.assertEqual(importer.run(self.db,[change],True)['counts']['repeated'],3)
        self.assertFalse(list(importer.pending(self.db)))

    def test_rollback(self):
        files = self.fixtures()
        with self.assertRaises(ValueError):
            importer.run(self.db,[files[0],self.file('apple','BEGIN:VCARD')],True)
        self.assertFalse(store.network_profiles(self.db))

    def test_ambiguous_identical_names(self):
        file = self.file('google','Name,Email 1 - Value\nJo Hall,\nJo Hall,\n,j@example.org')
        report = importer.run(self.db,[file],True)
        self.assertEqual(report['counts'],dict(rows=3,create=1,ambiguous=1,invalid=1))
        self.assertEqual(importer.run(self.db,[file],True)['counts']['repeated'],2)

    def test_weak_keys(self):
        file = self.file('google','Name,Phone 1 - Value\nJo Hall,07700900123\nJo Hall,07700900123\nJo A Hall,\nJ Hall,07700900123')
        result = importer.run(self.db,[file],True)
        self.assertEqual(result['counts'],dict(rows=4,create=1,ambiguous=3))
        self.assertEqual(result['people'],1)

    def test_split_identifiers(self):
        file = self.file('google','Name,Email 1 - Value,Phone 1 - Value\nJo Hall,j@example.org,\nBen May,,+447700900123\nJo Hall,j@example.org,+447700900123')
        importer.run(self.db,[file],True)
        row, = list(importer.pending(self.db))
        self.assertEqual([p['id'] for p in row['candidates']],[1,2])
        self.assertEqual(row['reason'],'ambiguous')
