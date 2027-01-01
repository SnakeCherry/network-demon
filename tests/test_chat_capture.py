from collections import OrderedDict
from threading import RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from the_networker import chat_capture, graph, lookup, profile_details, store, workspace


def change(kind,people,value,inferred=False):
    return dict(kind=kind,people=people,value=value,inferred=inferred)


class ChatCapture(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Asher Hall'),('Erik Lee'),('May West')")
        self.host=SimpleNamespace(db=self.db,desktop=True,planner=Mock(),captures=OrderedDict(),lock=RLock())

    def propose(self,text,*rows,intent='add'):
        result=dict(intent=intent,changes=list(rows))
        self.host.planner.predict.side_effect=None
        self.host.planner.predict.return_value=result
        if intent=='correct':
            edit=dict(operation='remove',people=['Erik'],value='') if 'Erik' in text else dict(
                operation='revise',people=[],value=rows[0]['value'])
            self.host.planner.predict.side_effect=[result,edit]
        return chat_capture.interpret(self.host,dict(text=text,session='s'))

    def save(self,draft,*indices):
        return workspace.action(self.host,dict(action='save-capture',session='s',
                                token=draft['token'],selected=list(indices)))

    def test_group_and_correction(self):
        group=['Me','Asher','Erik']
        first=self.propose('Asher knows Erik, and we used to all cook together in 1st year',
            change('link',group[1:],'Acquaintances'),change('memory',group,'We used to cook in 1st year'),
            change('relationship',['Asher'],'Friend',True))
        self.assertFalse(self.db.execute('SELECT * FROM shared_events').fetchall())
        self.save(first,0,1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM claims').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT weight FROM friendships').fetchone()[0],1)
        with self.assertRaises(ValueError):
            self.save(first,1)
        self.save(self.propose('We went to Spain too',change('memory',group,'We went to Spain')),0)
        self.assertIn('Erik Lee',self.host.planner.predict.call_args.args[1]['previous']['people'])
        edit=self.propose('Actually Erik wasn’t there',change('memory',group[:2],'We went to Spain'),intent='correct')
        self.assertIn('Erik Lee',edit['changes'][0]['before']['people'])
        self.save(edit,0)
        self.assertEqual([p['id'] for p in lookup.find(self.db,'Spain')],[1])
        self.host.sessions=OrderedDict()
        result=workspace.action(self.host,dict(action='ask',session='s',question='Who did I cook with in first year?'))
        self.assertEqual([p['id'] for p in result['rows']],[1,2])
        self.assertFalse(lookup.find(self.db,'Who did I cook with in second year?'))
        self.assertEqual(len([n for n in graph.build(self.db)['nodes'] if n.startswith('memory:')]),2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM shared_events').fetchone()[0],2)

    def test_independent_drafts_can_be_saved_out_of_order(self):
        first=self.propose('May enjoys flying',change('likes',['May'],'flying'))
        second=self.propose('May likes skiing',change('likes',['May'],'skiing'))
        skipped=self.propose('May likes walking',change('likes',['May'],'walking'))
        with self.assertRaises(ValueError):
            chat_capture.save(self.host,dict(session='other',token=first['token'],selected=[0]))
        chat_capture.cancel(self.host,dict(session='s',token=skipped['token']))
        self.save(second,0)
        self.save(first,0)
        for draft in (first,second,skipped):
            with self.assertRaises(ValueError):
                self.save(draft,0)
        self.assertEqual({r[0] for r in self.db.execute('SELECT value FROM claims')},{'flying','skiing'})

    def test_repeated_or_cancelled_drafts_cannot_save(self):
        self.host.sessions={}
        first=self.propose('May enjoys flying',change('likes',['May'],'flying'))
        second=self.propose('May likes flying',change('likes',['May'],'flying'))
        self.save(first,0)
        with self.assertRaises(ValueError):
            self.save(second,0)
        draft=self.propose('May enjoys dancing',change('likes',['May'],'dancing'))
        chat_capture.cancel(self.host,dict(session='s'))
        with self.assertRaises(ValueError):
            self.save(draft,0)

    def test_shared_edit_and_stale_correction(self):
        self.save(self.propose('May and Erik sailed',change('memory',['May','Erik'],'They sailed')),0)
        draft=self.propose('Correction, they skated',change('memory',['May','Erik'],'They skated'),intent='correct')
        event=lookup.describe(self.db,2)['entries'][0]
        profile_details.change(self.db,2,dict(person='Erik Lee',kind='memory',ref=lookup.citation(event),
                               old='They sailed',replacement='They walked'))
        self.assertEqual(lookup.describe(self.db,3)['entries'][0]['value'],'They walked')
        with self.assertRaises(ValueError):
            self.save(draft,0)

    def test_untrusted_or_ambiguous_names_and_atomic_save(self):
        with self.assertRaises(ValueError):
            self.propose('Asher likes chess',change('likes',['May'],'chess'))
        draft=self.propose('Asher likes chess and May moved to Cardiff',
                           change('likes',['Asher'],'chess'),change('location',['May'],'Cardiff'))
        with self.db:
            self.db.execute("UPDATE contacts SET name='May Brown' WHERE id=3")
            self.db.execute("INSERT INTO contacts(name) VALUES ('Asher Smith')")
        with self.assertRaises(ValueError):
            self.save(draft,0,1)
        with self.assertRaises(ValueError):
            self.propose('Asher likes chess',change('likes',['Asher'],'chess'))
        self.assertFalse(self.db.execute('SELECT * FROM claims').fetchall())

    def test_update_and_search(self):
        for place in ['Paris','Bristol']:
            draft=self.propose('Erik moved to '+place,change('location',['Erik'],place))
            self.save(draft,0)
        self.assertEqual(draft['changes'][0]['before']['value'],'Paris')
        self.assertEqual([e['value'] for e in lookup.describe(self.db,2)['entries']],['Bristol'])
        self.assertEqual(self.propose('Where is Erik?',intent='search'),dict(search=True))
        self.host.planner.predict.return_value=None
        self.assertTrue(chat_capture.interpret(self.host,dict(text='May likes jazz',session='s'))['unavailable'])

    def test_rename_in_chat_without_previous_fact(self):
        from the_networker import chat_route
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Leo'),('Leo Bell')")
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
                VALUES(4,'phone','+447700900543','phone','manual','','accepted')""")
            self.db.execute('INSERT INTO friendships(a,b,weight) VALUES(1,4,2)')
        self.host.planner.predict.side_effect=[dict(tool='update',term=''),
                                               dict(action='rename',current='Leo',replacement='Leo Orr')]
        result=chat_route.route(self.host,dict(text="Update Leo's name to Leo Orr",session='s'))
        self.assertEqual(len(result['rename']),2)
        target=next(p for p in result['rename'] if p['name']=='Leo')
        self.assertIn('0543',str(target['clues']))
        self.assertNotIn('+447700',str(target['clues']))
        self.assertIn('Asher Hall',str(target['clues']))
        self.assertEqual(store.contact(self.db,4)['name'],'Leo')
        request=dict(action='rename-contact',id=target['id'],expected=target['name'],newName=target['replacement'])
        workspace.action(self.host,request)
        self.assertEqual(store.contact(self.db,4)['name'],'Leo Orr')
        self.assertEqual(store.contact(self.db,5)['name'],'Leo Bell')
        with self.assertRaises(ValueError):
            workspace.action(self.host,request)

    def test_disambiguate_detail_and_question(self):
        from the_networker import chat_route
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Asher West')")
        self.host.sessions=OrderedDict()
        query=workspace.action(self.host,dict(action='ask',session='a',question='What does Asher like?'))
        self.assertEqual({r['question'] for r in query['choices']},{'What does 1 like','What does 4 like'})
        self.host.planner.predict.side_effect=[dict(tool='update',term=''),dict(action='other'),dict(personal=False),
            dict(intent='add',changes=[change('likes',['Asher'],'chess')])]*2
        item=dict(session='a',text='Asher likes chess')
        choices=chat_route.route(self.host,item)
        self.assertEqual(len(choices['choices']),2)
        item['choices']={'asher':dict(id=4,name='Asher West')}
        draft=chat_route.route(self.host,item)
        self.assertEqual(draft['changes'][0]['people'],['Asher West'])

    def test_account_activity_and_fandom_are_not_relationships(self):
        from the_networker import chat_route
        text='May has a video account @may42 and posts sci-fi edits. She loves sci-fi.'
        self.host.planner.predict.side_effect=[dict(tool='update',term=''),dict(action='other'),
            dict(personal=True,person='May',facts=[dict(kind='detail',value='video account @may42'),
                dict(kind='detail',value='posts sci-fi edits'),dict(kind='likes',value='sci-fi')])]
        draft=chat_route.route(self.host,dict(session='s',text=text))
        self.assertEqual([row['people'] for row in draft['changes']],[['May West']]*3)
        self.assertEqual(self.db.execute('SELECT count(*) FROM claims').fetchone()[0],0)
        self.save(draft,0,1,2)
        self.assertEqual(self.db.execute("SELECT count(*) FROM claims WHERE contact=3 AND kind IN ('detail','likes')").fetchone()[0],3)
        for table in ('friendships','shared_events'):
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)

    def test_account_handle_must_be_present(self):
        self.host.planner.predict.return_value=dict(personal=True,person='May',
            facts=[dict(kind='detail',value='Instagram @wrong')])
        with self.assertRaises(ValueError):
            chat_capture.profile_facts(self.host.planner,'May has an Instagram account @may42')

    def test_name_components_keep_other_parts(self):
        from the_networker import chat_route
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES('Sam Lee Hall'),('Sam Lake')")
        for text,action,current,replacement,expected in [
            ("Sam Lee Hall's first name is Sami",'given','Sam Lee Hall','Sami','Sami Lee Hall'),
            ("Change his last name to de Silva",'surname','de Silva','de Silva','Sam Lee de Silva'),
            ("His first name is Sammy and last name is Grey",'rename','Sammy Grey','Sammy Grey','Sammy Grey'),
            ("Correct his name to Sami",'rename','','Sami','Sami Lee Hall')]:
            self.host.planner.predict.return_value=dict(action=action,current=current,replacement=replacement)
            result=chat_route.rename(self.host,dict(text=text,focus=4))
            self.assertEqual([p['replacement'] for p in result['rename']],[expected])
        self.assertEqual(store.contact(self.db,4)['name'],'Sam Lee Hall')
        self.host.planner.predict.return_value=dict(action='given',current='',replacement='Sam')
        self.assertNotIn('rename',chat_route.rename(self.host,dict(text='His first name is Sam',focus=4)))

    def test_linkedin_review_without_raw_messages(self):
        from unittest.mock import patch
        from the_networker import chat_route,chat_people,mobile
        text=("My note: We met | May West sent the following messages at noon "
              "Options for the message from May: Let's review your draft. Let's review your draft. "
              "Options for the message from Jo: I will call you at noon.")
        self.host.planner.predict.side_effect=[{'lines':[1,2]},{'summary':'May offered to review your draft.'}]
        with patch.object(chat_people,'owner',return_value=('Jo Lake',{'jo'})):
            draft=chat_route.route(self.host,dict(text=text,session='s'))
        self.assertTrue(draft['linkedin'])
        self.assertTrue(draft['changes'][0]['inferred'])
        self.assertTrue(draft['changes'][0]['value'].endswith('We met'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM claims').fetchone()[0],0)
        recap='May offered to review your draft. You met later.'
        chat_capture.save(self.host,dict(session='s',token=draft['token'],selected=[0],recap=recap))
        row=self.db.execute('SELECT contact,kind,value,quote FROM claims').fetchone()
        self.assertEqual(tuple(row)[:3],(3,'discussion',recap))
        self.assertNotIn('noon',row['quote'])
        self.assertNotIn(recap,str(mobile.snapshot(self.db)))
        self.host.sessions=OrderedDict()
        result=workspace.action(self.host,dict(action='ask',session='s',question='What did I discuss with May West?'))
        self.assertIn(recap,str(result['rows']))

        self.host.planner.predict.side_effect=None
        self.host.planner.predict.return_value=dict(tool='linkedin_recap',term='May West')
        result=chat_route.route(self.host,dict(text='What did May West and I discuss on LinkedIn?',session='s'))
        self.assertEqual([e['value'] for e in result['rows'][0]['entries']],[recap])


class SharedContact(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Alex Hall'),('Chris Lee'),('Sam West')")
        self.host=SimpleNamespace(db=self.db,desktop=True,planner=Mock(),captures=OrderedDict(),lock=RLock())

    def route(self,text,**kwargs):
        from the_networker import chat_route
        return chat_route.route(self.host,dict(session='s',text=text,**kwargs))

    def test_two_independent_links_only_after_review(self):
        from unittest.mock import patch
        with patch('the_networker.chat_people.primary',return_value=3):
            draft=self.route('Alex and I both know Chris Lee.')
            self.host.planner.predict.assert_not_called()
            self.assertEqual(len(draft['changes']),2)
            self.assertFalse(self.db.execute('SELECT * FROM friendships').fetchall())
            chat_capture.save(self.host,dict(session='s',token=draft['token'],selected=[0,1]))
            self.assertEqual([tuple(r) for r in self.db.execute('SELECT a,b,weight FROM friendships ORDER BY a')],
                             [(1,2,1),(2,3,1)])
            self.assertNotIn('token',self.route('She and I both know Chris',focus=1))

    def test_focus_and_ambiguity(self):
        self.assertIn('name',self.route('He and I both know Chris')['message'])
        self.db.execute("INSERT INTO contacts(name) VALUES ('Chris Jones')")
        text='He and I both know Chris'
        self.assertEqual(len(self.route(text,focus=1)['choices']),2)
        draft=self.route(text,focus=1,choices={'chris':dict(id=2,name='Chris Lee')})
        self.assertEqual(draft['changes'][0]['people'],['Alex Hall','Chris Lee'])
        self.assertEqual(draft['changes'][1]['value'],'Acquaintance')

    def test_questions_are_not_updates(self):
        self.host.planner.predict.return_value=None
        self.assertNotIn('token',self.route('Alex and I both know Chris?'))
        self.host.planner.predict.assert_called()
