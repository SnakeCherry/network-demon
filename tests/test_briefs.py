from threading import RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock,patch
from the_networker import briefs, chat_route, encounters, friendships, store, workspace


class MeetingBrief(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        owner=patch('the_networker.chat_people.owner',return_value=('Pat Finch',{'pat','pat finch'}))
        owner.start()
        self.addCleanup(owner.stop)
        self.host=SimpleNamespace(desktop=True,db=self.db,planner=Mock(),lock=RLock())
        self.db.executemany("INSERT INTO contacts(name) VALUES (?)",[(name,) for name in
            ('Pat Finch','Dana Rivers','Lee Hill','Lee Hill','Rory Hunt','Kit Hall','Alex Williams')])
        self.db.commit()

    def read(self,key=2):
        return workspace.action(self.host,dict(action='brief',id=key))['people'][0]

    def claim(self,key,kind,value,source='manual'):
        with self.db:
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
                VALUES(?,?,?,?,?,'','accepted')""",(key,kind,value,value,source))

    def test_namesakes_only_direct_mutuals(self):
        for a,b in [(1,3),(2,4),(2,3),(1,5),(2,6)]:
            friendships.set_link(self.db,a,b,'Friends')
        self.claim(2,'education','Durham')
        self.claim(1,'education','Durham University')
        self.claim(5,'education','Durham University')
        self.claim(2,'connection','Lee Hill')
        self.claim(2,'connection','Alex Williams')
        with self.db:
            self.db.execute("INSERT INTO shared_events(value,quote,speaker) VALUES('Group photo','Group photo',0)")
            self.db.execute("INSERT INTO photo_events VALUES(1,'digest')")
            self.db.execute('INSERT INTO event_members VALUES(1,2),(1,5)')
            self.db.execute("UPDATE contacts SET name='Lee West' WHERE id=3")
        data=self.read()
        self.assertEqual([(p['id'],p['name'],p['mine']) for p in data['mutual']],[(3,'Lee West','Friends')])
        self.assertEqual({p['id'] for p in data['others']},{4,6})
        self.assertEqual(data['common'],[dict(kind='education',name='Durham University')])
        self.assertNotIn('Group photo',str(data))
        friendships.set_link(self.db,1,3,'No longer friends')
        self.assertFalse(self.read()['mutual'])
        self.assertNotIn('Lee West',str(self.read()))
        friendships.set_link(self.db,1,3,'Friends')
        friendships.set_link(self.db,2,3,'No longer friends')
        self.assertFalse(self.read()['mutual'])

    def test_source_bearing_meeting_and_prompts(self):
        for key in [2,3,4]:
            name=store.contact(self.db,key)['name']
            encounters.save(self.host,dict(name=name,target=key,expected=name,event='Sky Fest' if key!=4 else 'Sky Lab',
                topic='Solar panels',followup='Email the report' if key==2 else ''))
        self.claim(2,'exchange','LinkedIn')
        self.claim(2,'email','hidden@example.test')
        self.claim(2,'discussion','Password is not a safe topic')
        self.claim(2,'likes','sailing')
        self.claim(2,'dislikes','sailing')
        result=briefs.prepare(self.db,dict(event='SkyFest'))
        self.assertEqual([p['id'] for p in result['people']],[2,3])
        dana=result['people'][0]
        self.assertEqual(dana['met'][0]['text'],'Sky Fest')
        self.assertEqual(dana['topics'][0]['text'],'Email the report')
        self.assertEqual(dana['interactions'][0]['text'],'Solar panels')
        self.assertEqual(dana['interactions'][0]['source'],'Meeting note')
        for value in ('hidden@','Password','sailing','LinkedIn'):
            self.assertNotIn(value,str(result))
        self.assertEqual(dana['mutual'],[])
        friendships.set_link(self.db,1,2,'No longer friends')
        self.assertEqual(self.read()['topics'],[])
        self.assertEqual(self.read()['relationship'],'No longer friends')

    def test_privacy_and_removed_contacts(self):
        for key in (True,'2',1,None,170):
            with self.assertRaises(ValueError):
                self.read(key)
        self.host.desktop=False
        with self.assertRaises(ValueError):
            self.read()
        self.host.desktop=True
        friendships.set_link(self.db,1,3,'Friends')
        friendships.set_link(self.db,2,3,'Dating')
        self.assertEqual(self.read()['mutual'][0]['reason'],'Dating')
        friendships.set_link(self.db,2,3,'No longer dating')
        self.assertFalse(self.read()['mutual'])
        self.claim(2,'followup','Send notes')
        self.db.execute('UPDATE contacts SET blocked=1 WHERE id=2')
        self.assertTrue(self.read()['restricted'])
        self.assertFalse(self.read()['topics'])

    def test_route_by_identity_and_event(self):
        self.host.planner.predict.return_value=dict(tool='brief',term='Lee')
        item=dict(text='Help me prepare for my catch-up with Lee',focus=2)
        self.assertEqual(len(chat_route.route(self.host,item)['choices']),2)
        item.update(choices={'lee':dict(id=4,name='Lee Hill')})
        self.assertEqual(chat_route.route(self.host,item),dict(tool='brief',id=4))
        self.host.planner.predict.return_value=dict(tool='event_brief',term='Moon Fest')
        self.assertEqual(chat_route.route(self.host,dict(text='Recap everyone from Moon Fest')),
                         dict(tool='brief',event='Moon Fest'))
        self.host.planner.predict.return_value=dict(tool='brief',term='Included by mistake')
        self.assertIn('message',chat_route.route(self.host,item))

    def test_local_question_is_suggested_only_for_current_evidence(self):
        self.claim(2,'discussion','You spoke about the solar bike demo.')
        reply=dict(number=1,topic='solar bike',question='Would you like to try the solar bike?')
        self.host.planner.predict.return_value=reply
        self.assertEqual(briefs.talking_point(self.host,2)['question'],reply['question'])
        self.host.planner.predict.return_value=dict(reply,topic='motor bike')
        self.assertFalse(briefs.talking_point(self.host,2))
        def retire(*args):
            self.db.execute("UPDATE claims SET state='revoked'")
            self.db.commit()
            return reply
        self.host.planner.predict.side_effect=retire
        self.assertFalse(briefs.talking_point(self.host,2))
        self.assertFalse(self.read()['interactions'])
