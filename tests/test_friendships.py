import json
import unittest
from the_networker import friendships as links, graph, identity, mobile, store


class Friends(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.executemany('INSERT INTO contacts(name) VALUES (?)',[('Jo Hall',),('Sam',),('Pat',)])
        self.db.commit()

    def test_link(self):
        links.set_link(self.db,2,1,'Friends')
        links.set_link(self.db,1,2,'Close friends')
        links.set_link(self.db,3,1,'Acquaintances')
        self.assertEqual(self.db.execute('select count(*) from friendships').fetchone()[0],2)
        self.assertIn('Jo Hall',links.query(self.db,'Who are Sam’s close friends?'))
        self.assertNotIn('Pat',links.query(self.db,'Who are Jo Hall’s friends?'))
        data=graph.build(self.db)
        self.assertEqual(graph.recommend(data,'Jo Hall')[0]['name'],'Sam')
        self.assertEqual(graph.recommend(data,'Sam')[0]['name'],'Jo Hall')
        self.assertIn('Close friends',graph.explain(data,'Sam','Jo Hall'))
        self.assertEqual(mobile.snapshot(self.db)['people'][1]['entries'][0]['target'],1)
        links.set_link(self.db,2,1,'Remove link')
        self.assertNotIn('Jo Hall',links.query(self.db,'Who knows Sam?'))
        identity.merge(self.db,2,1)
        self.assertIn('Sam',links.query(self.db,'Who knows Pat?'))

    def test_school(self):
        for key in (1,2):
            self.db.execute("insert into claims(contact,kind,value,quote,source,stamp,state) values (?,'education','Durham','','manual','','accepted')",(key,))
        self.db.commit()
        self.assertNotIn('Jo Hall',links.query(self.db,'Who knows Sam?'))
        self.assertEqual(graph.recommend(graph.build(self.db),'Sam'),[])
        with self.assertRaises(ValueError):
            links.set_link(self.db,1,1,'Friends')

    def test_number(self):
        number='+447700900123'
        item=dict(name=number,facts=[['phone',number]],observations=[])
        self.db.execute("insert into contact_imports(source,digest,occurrence,data) values ('whatsapp','fixture',0,?)",(json.dumps(item),))
        self.db.commit()
        result=links.add_phone(self.db,'Alex','+44 7700 900123',1)
        self.assertEqual(self.db.execute('select contact from contact_imports').fetchone()[0],result['id'])
        with self.assertRaises(ValueError):
            links.add_phone(self.db,'Alex','00447700900123')
        self.assertNotIn(number,str(mobile.snapshot(self.db)))
