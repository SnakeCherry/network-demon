import unittest
from types import SimpleNamespace
from collections import OrderedDict
from the_networker import store, workspace, conversation_store
from benchmarks.batch7 import save


class Search(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.host=SimpleNamespace(db=self.db,desktop=True,sessions=OrderedDict())
        for i,name in enumerate(['Jo Hall','Sam Bell','Lee Lee'],1):
            self.db.execute('INSERT INTO contacts(name) VALUES (?)',(name,))
            self.db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data,state,contact)
                VALUES ('whatsapp',?,0,'{}',?,?)""",(str(i),'pending' if i==3 else 'attached',i))
            text='They suggested 80,000 Hours for career advice about startups.' if i!=2 else 'You suggested a career resource about start-ups.'
            conversation_store.save(self.db,i,dict(memories=[dict(summary=text,line=12,day='2026-10-01',question='How did it go?')]))
        self.db.commit()

    def ask(self,text):
        return workspace.action(self.host,dict(action='ask',session='s',question=text))

    def test_recall(self):
        for query in ['Who have I discussed startups with?', 'Who did I talk to about start-ups?', 'Find conversations about startups']:
            result=self.ask(query)
            self.assertEqual({p['id'] for p in result['rows']},{1,2})
            self.assertIn('Line 12',result['rows'][0]['hits'][0]['ref'])
        self.assertFalse(self.ask('Who mentioned art?')['rows'])
        for query in ['Who recommended career resources?','Who recommended 80000 Hours?']:
            self.assertEqual(self.ask(query)['subject'],1)
        self.assertEqual(self.ask('Tell me about them')['subject'],1)

    def test_restrictions(self):
        self.db.execute('update contacts set blocked=1 where id=2')
        self.db.commit()
        result=self.ask('What conversations should I follow up on?')
        self.assertEqual([p['id'] for p in result['rows']],[1])
        self.assertEqual(result['rows'][0]['hits'][0]['question'],'How did it go?')
        self.host.desktop=False
        self.assertNotIn('80,000 Hours',str(self.ask('Who recommended career resources?')))

    def test_interests(self):
        for key in (1,2):
            for kind,value in [('likes','Jazz'),('discussion','Music')]:
                self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
                    VALUES (?,?,?,'','test','','accepted')""",(key,kind,value))
        self.db.commit()
        result=self.ask('What interests do multiple contacts share?')
        self.assertEqual([g['title'] for g in result['groups']],['Jazz','Music'])
        self.assertNotEqual(result['groups'][0]['category'],result['groups'][1]['category'])
        self.db.execute("update claims set state='pending' where contact=1 and kind='likes'")
        self.db.commit()
        self.assertEqual(len(self.ask('Show shared interests')['groups']),1)

    def test_accepted_note(self):
        save(self.db,'I met Morgan. We discussed sailing.','Morgan')
        self.assertEqual(self.ask('Who discussed sailing?')['rows'][0]['name'],'Morgan')

    def test_recommendation_note(self):
        save(self.db,'Morgan recommended a photography course.','Morgan')
        self.assertEqual(self.ask('Who recommended photography courses?')['rows'][0]['name'],'Morgan')
        self.assertEqual(self.ask('Who should I follow up with about photography?')['rows'],[])
