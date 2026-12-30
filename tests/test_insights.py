import unittest
from datetime import date
from benchmarks.batch7 import save
from the_networker import store, insights, lookup, graph, mobile


class Insights(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def claim(self,key,kind,value,source='book'):
        with self.db:
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,created)
                VALUES (?,?,?,?,?,'','accepted','2024-01-01')""",(key,kind,value,value,source))

    def test_conflicting_preference(self):
        save(self.db,'Lee dislikes jazz.','Lee')
        self.claim(1,'likes','Jazz')
        self.assertFalse(lookup.find(self.db,'Who likes jazz?'))
        self.assertNotIn('likes:jazz',graph.build(self.db)['nodes'])
        self.assertNotIn('likes',[e['kind'] for e in mobile.snapshot(self.db)['people'][0]['entries']])
        suggestion = insights.report(self.db,1)[0]['suggestions'][0]
        self.assertEqual(suggestion['reason'],'conflict')
        self.assertEqual(len(suggestion['evidence']),2)
        insights.dismiss(self.db,1,suggestion['fingerprint'])
        self.assertFalse(any(s['reason']=='conflict' for s in insights.report(self.db,1)[0]['suggestions']))
        self.assertEqual(len(store.profile(self.db,1)['claims']),1)
        self.claim(1,'likes','jazz','new')
        self.assertEqual(insights.report(self.db,1)[0]['suggestions'][0]['reason'],'conflict')

    def test_delayed_capture(self):
        save(self.db,'Lee dislikes jazz.','Lee')
        save(self.db,'Lee likes jazz.','Lee',1,interest='jazz')
        with self.db:
            self.db.execute("UPDATE notes SET created='2020-01-01' WHERE id=2")
        self.assertFalse(lookup.find(self.db,'Who likes jazz?'))
        self.assertEqual([e['note'] for e in insights.report(self.db,1)[0]['history']],[2,1])

    def test_age_gaps_and_holds(self):
        save(self.db,'Lee likes jazz.','Lee',interest='jazz')
        self.claim(1,'affiliation','Oak')
        def reasons(day):
            return [s['reason'] for s in insights.report(self.db,1,day)[0]['suggestions']]
        self.assertNotIn('age',reasons(date(2024,12,30)))
        self.assertIn('age',reasons(date(2024,12,31)))
        self.claim(1,'affiliation','Pine')
        self.assertIn('check',reasons(date(2025,1,1)))
        self.assertIn('gap',reasons(date(2025,1,1)))
        with self.db:
            self.db.execute('UPDATE contacts SET blocked=1')
        self.assertEqual(insights.report(self.db),[])
        self.assertFalse(insights.report(self.db,1)[0]['connections'])

    def test_shared(self):
        for i,name in enumerate(('Lee','Jo','Kim'),1):
            start = '2011' if i==2 else '2020'
            end = '2012' if i==2 else '2022'
            save(self.db,f'{name} worked at Oak from {start} to {end}.',name,former='Oak')
            self.claim(i,'education','Hill')
            self.claim(i,'specialism','Robotics')
        self.claim(3,'education','Hill','other')
        rows=insights.report(self.db,1)[0]['connections']
        self.assertEqual([r['id'] for r in rows],[3,2])
        self.assertEqual(len(rows[0]['shared']),3)
        self.assertEqual(rows[1]['shared'][0]['timing'],'separate')
        self.assertEqual(self.db.execute('SELECT count(*) FROM tasks').fetchone()[0],0)

    def test_fill(self):
        save(self.db,'Sam likes jazz.','Sam')
        gap = next(s for s in insights.report(self.db,1)[0]['suggestions'] if s['field']=='expertise')
        insights.fill(self.db,1,gap['fingerprint'],'solar power')
        self.assertTrue(lookup.find(self.db,'Who specialises in solar power?'))
        with self.assertRaises(ValueError):
            insights.fill(self.db,1,gap['fingerprint'],'other')
        self.assertEqual(len(store.profile(self.db,1)['history']),1)
        self.assertFalse(self.db.execute('SELECT 1 FROM tasks').fetchone())
