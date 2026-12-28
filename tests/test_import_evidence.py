import unittest
import base64
import json
from network_demon import importer, graph, contact_rules, mobile, enrichment
from tests import test_importer


class Evidence(test_importer.ImportFixture, unittest.TestCase):
    def test_school(self):
        rules = {'education':{'River':['River School'],"St Jude's":['North University','Jude College']}}
        for name in ['Jo(River) - RIVER','Jo - River','Jo(River)']:
            item=dict(name=name,facts=[])
            contact_rules.prepare(item,rules)
            self.assertEqual((item['name'],item['education']),('Jo',['River School']))
        file=self.file('apple',"BEGIN:VCARD\nFN:Jo Hall - St Jude’s\nEND:VCARD")
        importer.run(self.db,[file],True,rules=rules)
        self.assertEqual({e['target'] for e in graph.build(self.db)['edges']},
                         {'education:north university','education:jude college'})
        item=dict(name='River Song',facts=[])
        contact_rules.prepare(item,rules)
        self.assertNotIn('education',item)

    def test_evidence(self):
        photo=b'\xff\xd8\xff'+b'a'*500
        raw=base64.b64encode(photo).decode()
        file=self.file('apple',f'BEGIN:VCARD\nFN:Jo Hall\nNOTE:Likes: chess\\nPrivate reminder\nPHOTO;ENCODING=b:{raw[:30]}\n {raw[30:]}\nEND:VCARD')
        for _ in range(2):
            importer.run(self.db,[file],True)
        self.assertEqual([r[0] for r in self.db.execute('SELECT payload FROM import_photos')],[photo])
        self.assertEqual([tuple(r) for r in self.db.execute('SELECT kind,state FROM claims ORDER BY id')],
                         [('likes','pending'),('contact_note','pending')])
        self.assertFalse(graph.build(self.db)['edges'])
        enrichment.review(self.db,2,'accept',contact=1)
        self.assertNotIn('Private reminder',json.dumps(mobile.snapshot(self.db)))
        self.assertEqual(self.db.execute('select count(*) from tasks').fetchone()[0],0)

    def test_country(self):
        file=self.file('google','Name,Phone 1 - Value\nJo Hall,07700900123\nJo,+447700900123\nJo Hall,+447700900123')
        result=importer.run(self.db,[file],True,rules={'region':'GB'})
        self.assertEqual(result['counts']['normalised_numbers'],1)
        self.assertEqual(result['counts']['match'],1)
        row,=list(importer.pending(self.db))
        self.assertEqual(row['candidates'][0]['score'],65)
        self.assertEqual(contact_rules.phone('012345', 'GB'),'012345')
        self.assertEqual(contact_rules.phone('07700900123', None),'07700900123')

    def test_no_name(self):
        file=self.file('apple','BEGIN:VCARD\nTEL:+447700900123\nNOTE:Likes: tennis\nEND:VCARD')
        result=importer.run(self.db,[file],True)
        self.assertEqual(result['people'],0)
        row,=list(importer.pending(self.db))
        self.assertEqual(row['reason'],'unnamed')
        with self.assertRaises(ValueError):
            importer.resolve(self.db,row['id'])
