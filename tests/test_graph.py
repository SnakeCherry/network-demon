import unittest

from the_networker import graph, identity, store
from tests.test_intent import proposal


class Graph(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def add(self, name, text, **fields):
        key = store.capture(self.db, text)
        store.propose(self.db, key, lambda *_: proposal(name=name, **fields))
        return store.decide(self.db, key, True)

    def test_shared_employers_and_corrections(self):
        self.add('Lin', 'Lin worked at Oak.', former='Oak')
        self.add('Mo', 'Mo works for OAK.', employer='OAK')
        data = graph.build(self.db)
        result = graph.explain(data, 'Lin', 'Mo')
        self.assertIn('Possible link', result)
        self.assertIn('note 1', result)
        self.assertIn('note 2', result)
        self.assertNotIn('Recorded relationship', result)
        self.assertIn('Mo', graph.explain(data, 'Oak'))
        identity.correct(self.db, 2, 'employer', 'OAK', 'Elm')
        self.assertIn('No supported path', graph.explain(graph.build(self.db), 'Lin', 'Mo'))

    def test_direct_and_multihop(self):
        self.add('Lee', 'Lee knows Kim.')
        self.add('Kim', 'Kim works at Oak.', employer='Oak')
        self.add('Eva', 'Eva works at Oak.', employer='Oak')
        self.add('Amy', 'Amy offered to introduce me to Eva.')
        data = graph.build(self.db)
        self.assertIn('Recorded relationship', graph.explain(data, 'Kim', 'Lee'))
        self.assertIn('No supported path', graph.explain(data, 'Lee', 'Amy', 3))
        self.assertIn('Offered introduction', graph.explain(data, 'Lee', 'Amy', 4))
        self.assertNotIn('Recorded relationship', graph.explain(data, 'Amy', 'Eva'))
        self.assertIn('Eva', graph.explain(data, 'Kim'))
        self.assertNotIn('Amy', graph.explain(data, 'Lee'))

    def test_ambiguous_and_unaccepted(self):
        self.add('Lee', 'Lee knows Kim.')
        self.add('Kim', 'Kim likes jazz.')
        self.add('Kim', 'Kim likes jazz.')
        data = graph.build(self.db)
        self.assertEqual(data['unresolved'][0]['candidates'], ['2', '3'])
        with self.assertRaises(ValueError):
            graph.resolve(data, 'Kim')
        self.assertIn('No supported path', graph.explain(data, '2', '3'))
        identity.merge(self.db, 2, 3)
        self.assertIn('Recorded relationship', graph.explain(graph.build(self.db), 'Lee', 'Kim'))
        key = store.capture(self.db, 'Lee works at TheBank.', 1)
        store.propose(self.db, key, lambda *_: proposal(employer='TheBank'))
        self.assertNotIn('company:thebank', graph.build(self.db)['nodes'])

    def test_private_export(self):
        import tempfile
        from pathlib import Path
        self.add('Tim', 'Tim likes </script><img src=x>.')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'map.html'
            graph.export_html(graph.build(self.db), path)
            self.assertNotIn('</script><img', path.read_text())
            with self.assertRaises(FileExistsError):
                graph.export_html(graph.build(self.db), path)

    def test_free_text_connection_never_moves_to_a_later_namesake(self):
        self.add('Lee','Lee knows Kim.')
        self.add('Kim','Kim likes jazz.')
        identity.edit_contact(self.db,'rename-contact',2,'Kim','Kim Park')
        self.assertEqual(graph.build(self.db)['edges'][0]['target'],'2')
        self.add('Kim','Kim likes piano.')
        data=graph.build(self.db)
        self.assertFalse(any(e['kind']=='connection' for e in data['edges']))
        self.assertEqual(len(data['unresolved']),1)

    def test_context_rank_and_repeated_notes(self):
        self.add('Jo', 'Jo works at Oak. Jo worked at Pine.', employer='Oak', former='Pine')
        self.add('Ash', 'Ash works at Oak.', employer='Oak')
        self.add('Zoe', 'Zoe works at Oak. Zoe worked at Pine.', employer='Oak', former='Pine')
        self.add('Kay', 'Kay knows Jo.')
        for _ in range(3):
            key = store.capture(self.db, 'Ash works at Oak.', 2)
            store.propose(self.db, key, lambda *_: proposal(employer='Oak'))
            store.decide(self.db, key, True)
        data = graph.build(self.db)
        for mode in ('count', 'rarity'):
            for _ in range(2):
                routes = graph.rank(data, list(graph.paths(data, '1', depth=2)), mode)
                self.assertEqual(list(dict.fromkeys(r['path'][-1] for r in routes)), ['4','3','2'])
                data['edges'].reverse()

    def test_generic_meeting_never_establishes_path(self):
        self.add('Mo', 'I met Mo at work.')
        self.add('Lin', 'I met Lin at work.')
        self.assertIn('No supported path', graph.explain(graph.build(self.db), 'Mo', 'Lin'))
