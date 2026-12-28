import unittest
from itertools import product

from benchmarks.batch7 import save
from network_demon import temporal, store, graph, identity, conversation


class Dates(unittest.TestCase):
    def test_oracle(self):
        # Generate actual inclusive months independently from the production bounds.
        values = {'2019': range(12), '2019-12': [11], '2020': range(12,24), '2020-01': [12]}
        periods = [(dict(start=s, end=e), [(a,b) for a,b in product(values[s], values[e]) if a<=b])
                   for s,e in product(values, repeat=2)]
        for (a, aa), (b, bb) in product(periods, repeat=2):
            if not aa or not bb:
                continue
            outcomes = {max(u,w)<=min(v,x) for (u,v),(w,x) in product(aa,bb)}
            expected = 'possible' if len(outcomes)>1 else 'overlap' if True in outcomes else 'separate'
            self.assertEqual(temporal.relation(a,b), expected)

    def test_rehire_and_attribution(self):
        note = ('Ken worked at Oak from 2010 to 2012. He worked at Oak from 2020 to 2022. '
                'His son worked at Oak from 2015 to 2016.')
        entries = temporal.extract(note, 'Ken', dict(former='Oak'))
        self.assertEqual(len(entries), 2)
        other = [dict(start='2015', end='2016')]
        self.assertEqual(temporal.compare([dict(periods=entries)], [dict(periods=other)])[2], 'separate')
        self.assertFalse(temporal.extract('Ken worked at Oak from 2020 to 2010.', 'Ken', dict(former='Oak')))

    def test_context_and_corrections(self):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        for name in ['Ken', 'Joy']:
            save(db, f'{name} worked at Oak in Leeds on the Tax team from 2019-02 to 2022-07. '
                 f'{name} studied at Yale from 2013 to 2016.', name, former='Oak')
        result = graph.explain(graph.build(db), 'Ken', 'Joy')
        self.assertIn('shared city, team', result)
        self.assertIn('Yale', result)
        self.assertIn('Yale', conversation.answer(db, 'Where did Ken study?')[0])
        identity.correct(db, 1, 'education', 'Yale', None)
        identity.correct(db, 1, 'former', 'Oak', 'Elm')
        self.assertIn('No supported path', graph.explain(graph.build(db), 'Ken', 'Joy'))

    def test_finished_job_cannot_double_as_current(self):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        save(db, 'Alex worked at Oak from 2015 to 2019.', 'Alex', former='Oak', employer='Oak')
        self.assertEqual(store.profile(db, 1)['history'][0]['facts'], {'former':'Oak'})
