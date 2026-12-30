from types import SimpleNamespace
import unittest
from network_demon import workspace,store,workplace,insights,conversation_store,recaps,lookup,friendships


class ProfileDetails(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.host=SimpleNamespace(db=self.db,desktop=True,sessions={})
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall'),('Sam')")

    def change(self,kind,value,ref,replacement,**extra):
        return workspace.action(self.host,dict(action='change-detail',id=1,person='Jo Hall',
            kind=kind,old=value,ref=ref,replacement=replacement,**extra))

    def entry(self,kind):
        return next(e for e in lookup.describe(self.db,1)['entries'] if e['kind']==kind)

    def test_one_fact(self):
        workplace.save(self.db,1,dict(person='Jo Hall',company='Oak',role='Manager',confirmed=True,source='direct'))
        ref=lookup.citation(self.entry('role'))
        self.change('role','Manager',ref,'Designer')
        with self.assertRaises(ValueError):
            self.change('role','Manager',ref,None)
        self.change('role','Designer',ref,None)
        self.assertEqual([e['value'] for e in lookup.describe(self.db,1)['entries']],['Oak'])

    def test_correction(self):
        insights.detail(self.db,1,dict(person='Jo Hall',value='likes skating'))
        ref=lookup.citation(self.entry('likes'))
        self.host.desktop=False
        with self.assertRaises(ValueError):
            self.change('likes','skating',ref,'baking')
        self.host.desktop=True
        self.change('likes','skating',ref,'baking')
        self.assertEqual(self.entry('likes')['value'],'baking')
        with self.assertRaises(ValueError):
            self.change('likes','skating',ref,None)
        self.change('likes','baking',lookup.citation(self.entry('likes')),None)
        self.assertFalse(lookup.describe(self.db,1)['entries'])

    def test_recap_and_friend(self):
        with self.db:
            self.db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data,state,contact)
                VALUES('whatsapp','1',0,'{}','attached',1)""")
            conversation_store.save(self.db,1,dict(memories=[dict(summary='Summary',line=1,day='2026-05-01',question='Ask?')]))
        ref=str(recaps.profile(self.db,1)[0]['id'])
        self.change('recap','Summary',ref,'Updated')
        self.assertEqual(recaps.profile(self.db,1)[0]['question'],'')
        self.change('recap','Updated',ref,None)
        self.assertFalse(recaps.profile(self.db,1))
        friendships.set_link(self.db,1,2,'Friends')
        stamp=self.db.execute('select updated from friendships').fetchone()[0]
        self.change('friendship','Friends',stamp,None,other=2)
        self.assertFalse(self.db.execute('select * from friendships').fetchall())
