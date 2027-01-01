import threading
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock,patch
from the_networker import chat_people,chat_capture,chat_route,store,workspace,query_plan


class People(TestCase):
    def test_linkedin_profile_qualifier(self):
        self.db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data,state,contact)
            VALUES('linkedin','e',1,'{}','attached',4)""")
        result=chat_route.route(self.host,dict(text='Jo from LinkedIn'))
        self.assertEqual(result['question'],'Tell me about 4')
        self.host.planner.predict.assert_not_called()

    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        config=patch('the_networker.contact_rules.load',return_value={'owner':{'name':'Alex Gray','aliases':['Alex']}})
        config.start()
        self.addCleanup(config.stop)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES('alex'),('Alex Gray'),('Jo'),('Jo Bell'),('Sam West')")
            self.db.execute("INSERT INTO contact_imports(source,digest,occurrence,data,state,contact) VALUES('vcf','d',1,'{}','attached',3)")
            self.db.execute("INSERT INTO import_photos VALUES('avatar',X'00')")
            self.db.execute("INSERT INTO import_photo_links VALUES(1,'avatar')")
        self.host=SimpleNamespace(db=self.db,desktop=True,planner=Mock(),lock=threading.RLock(),sessions={})
        self.choices={'jo':dict(id=4,name='Jo Bell')}

    def test_self_aliases_and_profile(self):
        for name in ['Me','I','Alex','ALEX GRAY','myself']:
            self.assertEqual(chat_capture.resolve(self.db,name,'',{}),0)
            self.assertEqual(chat_people.primary(self.db),2)
        for request in ['Tell me about me','What do you know about me?','Tell me about alex','Alex Gray']:
            result=chat_people.bind_question(self.db,request)
            self.assertEqual(result['question'],'Tell me about 2')
            self.assertEqual(result['identities'][0]['selfName'],'Alex Gray')
        self.assertEqual(chat_people.bind_question(self.db,'Who am I?')['message'],'You’re Alex Gray.')
        self.assertEqual(chat_people.matches(self.db,'Alexandra'),[])
        result=dict(intent='add',changes=[dict(kind='memory',people=['Alex Gray','Sam'],value='We went skiing')])
        row=chat_capture.prepare(self.db,'Alex Gray and Sam went skiing',result,{},None)[0]
        self.assertTrue(row['speaker'])
        self.assertEqual(row['ids'],[5])

    def test_read_paths_and_photo(self):
        for text in ['Jo','Who knows Jo?', 'How are Jo and Sam connected?', 'Show timeline for Jo',
                     'What did Jo say about chess?', 'Where does Jo work?', 'Who are Jo’s friends?']:
            first=chat_people.bind_question(self.db,text)
            self.assertEqual(first['ambiguous'],'jo',text)
            self.assertEqual(first['choices'][0]['avatar'],'avatar')
            self.assertNotIn('avatar',first['choices'][1])
            answer=chat_people.bind_question(self.db,text,self.choices)
            self.assertIn('4',answer['question'])
        self.assertFalse(chat_people.bind_question(self.db,'Search emails for Jo'))
        self.assertEqual(chat_people.bind_question(self.db,'Tell me about Jo Bell')['question'],'Tell me about 4')
        with self.assertRaises(ValueError):
            chat_people.choose(self.db,'Jo',{'jo':dict(id=4,name='Stale')})

    def test_views_and_compound_filters(self):
        for tool in ['photos','map']:
            self.host.planner.predict.return_value=dict(tool=tool,term='Jo')
            item=dict(text='Visualise Jo',session='s')
            self.assertEqual(chat_route.route(self.host,item)['ambiguous'],'jo')
            self.assertEqual(chat_route.route(self.host,dict(item,choices=self.choices))['term'],'#4')
        plan=('compound',query_plan.Plan('all',(('person','Jo'),('interest','chess'))))
        query=dict(action='ask',question='Jo and chess',session='s')
        self.assertIn('choices',workspace.action(self.host,query,planned=plan))
        self.assertNotIn('choices',workspace.action(self.host,dict(query,choices=self.choices),planned=plan))
