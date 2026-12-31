from collections import OrderedDict
from threading import RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
import time

from the_networker import (chat_route, evidence, friendships, graph, identity, lookup, mobile,
                           photo_faces, social, store, temporal_graph, workspace)


class StatusTests(TestCase):
    def setUp(self):
        db=self.db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Jo Lake'),('Sam West'),('Lee West'),('Pat Young')")
        self.host=SimpleNamespace(db=db,desktop=True,lock=RLock(),captures=OrderedDict(),
                                  sessions={},planner=Mock(),photo_drafts=OrderedDict())

    def propose(self,text,people,labels):
        self.host.planner.predict.side_effect=[dict(tool='relationship',term=''),
            dict(intent='update',people=people,labels=labels)]
        return chat_route.route(self.host,dict(session='s',text=text))

    def accept(self,draft,**kwargs):
        return workspace.action(self.host,dict(action='save-capture',session='s',
            token=draft['token'],selected=list(range(len(draft['changes']))),**kwargs))

    def media(self,digest):
        self.host.photo_drafts['p']=(time.monotonic(),digest,[bytes(512)]*2)
        photo_faces.save(self.host,dict(token='p',tags=[dict(id=1,name='Jo Lake'),dict(id=2,name='Sam West')]))

    def test_separate_axes_and_private_review(self):
        proposal=self.propose('Jo is dating Sam',['Jo','Sam'],['Dating'])
        self.assertTrue(proposal['changes'][0]['inferred'])
        self.assertFalse(social.current(self.db))
        self.accept(proposal)
        self.assertIn('Sam West · Dating',friendships.query(self.db,'Who knows Jo Lake?',private=True))
        self.assertNotIn('Dating',friendships.query(self.db,'Who knows Jo Lake?'))
        self.assertNotIn('Sam West',friendships.query(self.db,"Who are Jo Lake's friends?"))
        self.assertNotIn('Dating',str(mobile.snapshot(self.db)))
        question=dict(action='ask',question='Tell me about Jo Lake',session='s')
        self.assertIn('Dating',str(workspace.action(self.host,question)))
        self.host.desktop=False
        self.assertNotIn('Dating',str(workspace.action(self.host,question)))
        self.host.desktop=True
        draft=self.propose('Sam and Jo broke up but stayed friends',['Sam','Jo'],['No longer dating','Friends'])
        self.accept(draft)
        self.assertEqual(social.current(self.db)[1,2]['dating'],social.BREAKUP)
        self.assertIn('Sam West',friendships.query(self.db,"Who are Jo Lake’s friends?"))
        self.assertIn('No longer dating',str(temporal_graph.snapshot(self.db)[1][1]))
        self.assertEqual(evidence.audit(self.db)['pair_status'],1)

    def test_review_upgrades_only_the_matched_chat_detail(self):
        text='Sam is dating Jo Lake'
        with self.db:
            self.db.executemany("""INSERT INTO claims(contact,kind,value,quote,source,state,stamp)
                VALUES (2,'detail',?,?,'chat test','accepted','')""",
                [('dating Jo Lake',text),('likes chess','Sam likes chess')])
        draft=self.propose(text,['Sam','Jo Lake'],['Dating'])
        self.assertEqual(draft['changes'][0]['replaces'],'dating Jo Lake')
        self.assertEqual(len(draft['identities']),2)
        response=self.accept(draft)
        self.assertEqual(response['links'],[dict(left=1,right=2,label='Dating')])
        self.assertEqual(social.current(self.db)[1,2]['datingQuote'],text)
        self.assertEqual(self.db.execute('SELECT original_claim FROM pair_status').fetchone()[0],1)
        self.assertEqual(dict(self.db.execute('SELECT value,state FROM claims')),
                         {'dating Jo Lake':'revoked','likes chess':'accepted'})
        self.assertEqual(evidence.audit(self.db)['claims'],2)
        question=dict(session='s',text='Who is Sam dating?')
        self.host.planner.predict.side_effect=[dict(tool='relationship',term='Sam'),
            dict(intent='partners',people=['Me','Sam'],labels=[])]
        self.assertEqual(chat_route.route(self.host,question)['message'],'Jo Lake · Dating')

    def test_pair_in_update_does_not_become_a_single_profile_fact(self):
        self.host.planner.predict.side_effect=[dict(tool='update',term=''),
            dict(action='other',current='',replacement=''),
            dict(intent='update',people=['Jo','Sam West'],labels=['Dating'])]
        r=chat_route.route(self.host,dict(session='s',text='Jo and Sam West are an item'))
        self.assertEqual(r['changes'][0]['people'],['Jo Lake','Sam West'])
        self.assertFalse(social.current(self.db))

    def test_later_media_never_restores_friendship(self):
        self.media('first')
        friendships.set_link(self.db,1,2,'Close friends')
        friendships.set_link(self.db,2,3,'Friends')
        friendships.set_link(self.db,1,3,'Friends')
        self.accept(self.propose('Sam and Jo fell out',['Jo','Sam'],[social.ENDED]))
        self.media('later')
        self.assertEqual(photo_faces.pairs(self.db)[0]['count'],2)
        for question in ['Who knows Jo Lake?', 'Who are Jo Lake’s friends?']:
            self.assertNotIn('Sam West',friendships.query(self.db,question))
        data=graph.build(self.db)
        self.assertNotIn('Sam West',[r['name'] for r in graph.recommend(data,'Jo Lake')])
        self.assertIn('Historical context only',graph.explain(data,'Jo Lake','Sam West'))
        self.accept(self.propose('Sam and Jo are friends again',['Jo','Sam'],['Friends']))
        self.assertIn('Sam West',friendships.query(self.db,"Who are Jo Lake’s friends?"))
        self.assertFalse(social.current(self.db))

    @patch('the_networker.chat_people.owner',return_value=('Jo Lake',{'jo lake','jo'}))
    def test_self_stale_labels_and_merges(self,owner):
        with self.db:
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,state,stamp)
                VALUES (2,'relationship','Friend','old','manual','accepted','')""")
        draft=self.propose('Sam and I are no longer friends',['Me','Sam'],[social.ENDED])
        self.accept(draft)
        self.assertNotIn('Friend',str(lookup.describe(self.db,2)['entries']))
        self.assertNotIn('Sam West',friendships.query(self.db,"Who are Jo Lake’s friends?"))
        friendships.set_link(self.db,1,3,'Friends')
        identity.merge(self.db,2,3)
        self.assertFalse(self.db.execute('SELECT * FROM friendships').fetchall())
        self.assertEqual(social.current(self.db)[1,2]['friendship'],social.ENDED)
        identity.edit_contact(self.db,'delete-contact',2,'Sam West')
        self.assertFalse(social.current(self.db))
        identity.edit_contact(self.db,'restore-contact',2,'Sam West')
        self.assertTrue(social.current(self.db))

    def test_stale_draft_and_category_change_rejected(self):
        draft=self.propose('Jo and Sam are dating',['Jo','Sam'],[social.DATING])
        with self.assertRaises(ValueError):
            self.accept(draft,levels={'0':'Friends'})
        friendships.set_link(self.db,2,1,social.BREAKUP)
        with self.assertRaises(ValueError):
            self.accept(draft)
        self.assertEqual(social.current(self.db)[1,2]['dating'],social.BREAKUP)

    def test_clearing_status_never_revalidates_an_older_review(self):
        draft=self.propose('Jo and Sam are dating',['Jo','Sam'],[social.DATING])
        item=dict(action='pair',left=2,right=1,label=social.BREAKUP,revision='')
        workspace.action(self.host,item)
        friendships.set_link(self.db,1,2,social.CLEAR_DATING)
        self.assertFalse(social.current(self.db))
        with self.assertRaises(ValueError):
            self.accept(draft)
        with self.assertRaises(ValueError):
            workspace.action(self.host,item)
        workspace.action(self.host,dict(item,revision=social.revisions(self.db)['1:2']))
