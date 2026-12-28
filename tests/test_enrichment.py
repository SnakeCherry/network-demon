import unittest
from unittest.mock import patch

from benchmarks.batch8_baseline import setup, stage
from network_demon import enrichment as enrich, graph, identity, images, lookup, store


class Enrichment(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        setup(self.db)

    def attach(self, text):
        item = stage(self.db, 'Jo Hall\n' + text)
        images.review(self.db, item['image'], 3, 'Jo Hall')
        return item['image']

    def test_visibility(self):
        image = self.attach('Company: Oak\njo@elm.example')
        enrich.from_image(self.db, image)
        self.assertEqual(self.db.execute('SELECT count(*) FROM claims').fetchone()[0], 2)
        self.assertFalse(store.profile(self.db, 3)['claims'])
        with self.assertRaisesRegex(ValueError, 'differing'):
            enrich.review(self.db, 1, 'accept', contact=3)
        enrich.review(self.db, 1, 'accept', contact=3, confirm=True)
        person = lookup.describe(self.db, 3)
        self.assertEqual(person['encounters'], 1)
        self.assertIn('claim 1 · image:', lookup.render([person]))
        self.assertNotIn('jo@', lookup.render([person]))
        edges = graph.build(self.db)['edges']
        self.assertEqual([e['target'] for e in edges if e.get('claim')], ['company:oak'])
        enrich.review(self.db, 1, 'revoke', contact=3)
        enrich.review(self.db, 2, 'reject', contact=3)
        self.assertFalse(store.profile(self.db, 3)['claims'])

    def test_stale(self):
        self.attach('Role: Scientist')
        identity.correct(self.db, 3, 'employer', 'Elm', 'Ash')
        self.assertEqual(enrich.review(self.db, 1, 'accept', contact=3), 'stale')

    def test_merge(self):
        images.review(self.db, stage(self.db,'Kim Ray\nRole: Analyst')['image'], 2, 'Kim Ray')
        identity.merge(self.db, 1, 2)
        self.assertEqual(self.db.execute('SELECT state FROM claims').fetchone()[0], 'stale')

    @patch.object(enrich, 'entities')
    def test_public(self, fetch):
        def statement(qid):
            return dict(rank='normal', mainsnak=dict(datavalue=dict(value=dict(id=qid))))
        person = dict(labels=dict(en=dict(value='Jo Hall')), lastrevid=123,
                      claims=dict(P31=[statement('Q5')], P106=[statement('Q20')]))
        fetch.side_effect = [{'Q10':person}, {'Q20':dict(labels=dict(en=dict(value='Writer')))}]
        enrich.wikidata(self.db, 3, 'Q10')
        row = self.db.execute('SELECT * FROM claims').fetchone()
        self.assertEqual((row['value'],row['state']), ('Writer','pending'))
        self.assertIn('oldid=123', row['source'])
        self.assertNotIn('Jo Hall', str(fetch.call_args_list))
