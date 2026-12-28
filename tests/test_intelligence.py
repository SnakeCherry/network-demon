import unittest
from datetime import date
from itertools import product
from benchmarks.batch12 import fixture,CASES
from network_demon import conversation, intelligence, store, temporal


class Intelligence(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        fixture(self.db)

    def ask(self,q):
        return conversation.answer(self.db,q)[0]

    def test_queries(self):
        for q,yes,no in CASES:
            result = self.ask(q)
            for name in yes:
                self.assertIn(name+' (#',result,q)
            for name in no:
                self.assertNotIn(name+' (#',result,q)
        sequence = self.ask(CASES[0][0])
        self.assertIn('1 with imprecise dates',sequence)
        self.assertIn('1 with missing dates',sequence)
        self.assertIn('note 1',sequence)
        self.assertIn('No confirmed',self.ask('Who from River subsequently worked at North?'))
        self.assertIn('No confirmed',self.ask('Who worked at Oak in 2021?'))

    def test_oracle(self):
        values = {'2019': range(12), '2019-12':[11], '2020':range(12,24),'2020-01':[12]}
        periods = [(dict(start=a,end=b),[(u,v) for u,v in product(values[a],values[b]) if u<=v])
                   for a,b in product(values,repeat=2)]
        for (x,left),(y,right) in product(periods,repeat=2):
            if left and right:
                outcomes = {b<c for (_,b),(c,_) in product(left,right)}
                expected = 'possible' if len(outcomes)>1 else 'definite' if True in outcomes else 'excluded'
                self.assertEqual(temporal.precedes(x,y),expected)

    def test_do_not_invent_strength(self):
        profiles = store.network_profiles(self.db)
        def rank():
            return intelligence.activity(profiles,'at','Oak',date(2025,6,1))
        profiles[2]['history'] *= 20
        self.assertNotIn('Bea (#',rank())
        profiles[1]['held'] = True
        profiles[2]['blocked'] = True
        self.assertIn('Cy (#',rank())
        profiles[3]['history'][0]['created']='2099-01-01'
        self.assertIn('unknown activity',rank())

    def test_multiple_stints(self):
        from benchmarks.batch7 import save
        save(self.db,'May attended Bay from 2010 to 2011. May attended Bay from 2018 to 2020. '
             'May attended Hill from 2015 to 2016.', 'May')
        self.assertIn('May (#',self.ask('Who went from Bay to Hill?'))
        self.assertIn('May (#',self.ask('Who went from Hill to Bay?'))
