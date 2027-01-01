from collections import OrderedDict
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
import time
import threading
from the_networker import photo_faces,store,workspace,lookup,profile_details,chat_route,identity


class PhotoReview(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Sam'),('Pat'),('Alex')")
        self.host=SimpleNamespace(db=self.db,desktop=True,lock=threading.RLock(),photo_drafts=OrderedDict(),planner=Mock())
        self.tags=[dict(id=1,name='Sam'),dict(id=2,name='Pat'),None]

    def save(self,digest,remember=False):
        self.host.photo_drafts['token']=(time.monotonic(),digest,[bytes(512)]*3)
        return workspace.action(self.host,dict(action='save-photo',token='token',tags=self.tags,remember=remember))

    def test_pair_count_no_friendship_and_remove(self):
        self.save('one')
        self.assertFalse(self.db.execute('SELECT * FROM face_samples').fetchall())
        self.save('two',True)
        self.assertEqual(photo_faces.pairs(self.db),[dict(left=1,right=2,count=2)])
        self.assertFalse(self.db.execute('SELECT * FROM friendships').fetchall())
        self.assertEqual(self.db.execute('SELECT count(*) FROM face_samples').fetchone()[0],2)
        with self.assertRaises(ValueError):
            self.save('two')
        event=next(e for e in lookup.describe(self.db,1)['entries'] if e['claim']==-2)
        profile_details.change(self.db,1,dict(person='Sam',kind='memory',old=event['value'],
                               ref=lookup.citation(event),replacement=None))
        self.assertFalse(self.db.execute('SELECT * FROM face_samples').fetchall())
        self.assertEqual(photo_faces.pairs(self.db)[0]['count'],1)
        identity.merge(self.db,3,1)
        self.assertEqual(photo_faces.pairs(self.db),[dict(left=2,right=3,count=1)])

    def test_inferred_connections_follow_confirmed_photos(self):
        from the_networker import friendships
        self.save('one')
        self.tags[1]=dict(id=3,name='Alex')
        self.save('two')
        self.save('three')
        related=[]
        answer=friendships.query(self.db,'Who knows Sam?',related=related)
        self.assertEqual(related,[3,2])
        self.assertIn('Alex · Likely connection · 2 shared photos',answer)
        self.assertIn('Sam · Likely connection · 1 shared photo',friendships.query(self.db,'Who knows Pat?'))
        self.assertNotIn('Alex',friendships.query(self.db,"Who are Sam's friends?"))
        friendships.set_link(self.db,1,2,'Friends')
        self.assertIn('Pat · Friends · 1 shared photo',friendships.query(self.db,'Who knows Sam?'))
        self.assertLess(photo_faces.connection_strength(100),1)

    def test_reject_stale_duplicate_and_expired(self):
        for bad in [dict(id=1,name='Sam'),dict(id=2,name='Someone else')]:
            self.tags[1]=bad
            with self.assertRaises(ValueError):
                self.save('one')
        self.assertFalse(self.db.execute('SELECT * FROM shared_events').fetchall())
        self.host.photo_drafts['expired']=(time.monotonic()-2000,'photo',[])
        with self.assertRaises(ValueError):
            photo_faces.save(self.host,dict(token='expired',tags=[]))

    def test_ambiguous_and_weak_matches(self):
        class Similarity:
            def __matmul__(self,score):
                return score
        vector=Similarity()
        self.assertIsNone(photo_faces.suggest(vector,[(1,.35)]))
        self.assertIsNone(photo_faces.suggest(vector,[(1,.61),(2,.6)]))
        self.assertEqual(photo_faces.suggest(vector,[(1,.61),(1,.6),(2,.35)]),1)

    def test_route_uses_model_and_checks_terms(self):
        for tool in ['map','directory','new_contact','review','photos','unmatched']:
            self.host.planner.predict.return_value=dict(tool=tool,term='')
            self.assertEqual(chat_route.route(self.host,dict(text='A novel request'))['tool'],tool)
        self.host.planner.predict.return_value=dict(tool='map',term='Invented')
        self.assertIn('message',chat_route.route(self.host,dict(text='Draw my network')))
        self.host.planner.predict.return_value=dict(tool='whatsapp',term='boats')
        self.assertEqual(chat_route.route(self.host,dict(text='Dig up the chatter about boats'))['question'],
                         'Search WhatsApp for boats')

    def test_video_overlap_once_and_delete(self):
        from the_networker import friendships,graph
        tags=self.tags[:2]+[dict(id=3,name='Alex')]
        self.host.photo_drafts['clip']=(time.monotonic(),'digest',[bytes(512)]*3,[{1,2},{1,2},{3}])
        item=dict(action='save-photo',token='clip',tags=tags)
        result=workspace.action(self.host,item)
        self.assertEqual(result['pairs'],3)
        together,separate,other=photo_faces.pairs(self.db)
        self.assertEqual(together,dict(left=1,right=2,count=1,videos=1,overlap=1))
        self.assertGreater(photo_faces.strength(together),photo_faces.strength(separate))
        self.assertGreater(photo_faces.strength(separate),0)
        self.assertIn('Separate sampled frames',friendships.query(self.db,'Who knows Alex?'))
        self.assertIn('1 shared video',friendships.query(self.db,'Who knows Pat?'))
        self.assertTrue(list(graph.paths(graph.build(self.db),'1','3')))
        self.assertTrue(list(graph.paths(graph.build(self.db),'1','2')))
        self.save('still')
        self.assertIn('1 shared photo and 1 shared video',friendships.query(self.db,'Who knows Sam?'))
        event=next(e for e in lookup.describe(self.db,1)['entries'] if e['claim']==-result['event'])
        profile_details.change(self.db,1,dict(person='Sam',kind='memory',old=event['value'],
                               ref=lookup.citation(event),replacement=None))
        self.assertFalse(self.db.execute('SELECT * FROM video_sightings').fetchall())
        self.assertEqual(photo_faces.pairs(self.db),[dict(left=1,right=2,count=1)])

    def test_repeat_appearances_and_merge(self):
        tags=self.tags[:2]+[self.tags[0]]
        draft=(time.monotonic(),'clip',[bytes(512)]*3,[{1},{2},{1}])
        self.host.photo_drafts['clip']=draft
        item=dict(action='save-photo',token='clip',tags=tags)
        with self.assertRaises(ValueError):
            workspace.action(self.host,item)
        draft[-1][-1]={2}
        self.assertEqual(workspace.action(self.host,item)['count'],2)
        identity.merge(self.db,3,1)
        self.assertEqual(photo_faces.pairs(self.db),[dict(left=2,right=3,count=1,videos=1,overlap=1)])

    def test_video_clustering(self):
        from the_networker.video_faces import group
        class Face:
            def __matmul__(self,other):
                return float(self is other)
        a,b=Face(),Face()
        groups,n=group([[(a,'a'),(b,'b')],[],[(b,'again')],[(a,'later')]])
        self.assertEqual(n,4)
        self.assertEqual([g[2] for g in groups],[{1,4},{1,3}])

    def test_no_link_across_separate_clips(self):
        for index,tag in enumerate(self.tags[:2]):
            self.host.photo_drafts['clip']=(time.monotonic(),str(index),[bytes(512)],[{1}])
            workspace.action(self.host,dict(action='save-photo',token='clip',tags=[tag]))
        self.assertEqual(photo_faces.pairs(self.db),[])

class Portraits(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo'),('Jo Bell')")
        self.host=SimpleNamespace(db=self.db,desktop=True,photo_drafts={})
        self.a,self.b=dict(id=1,name='Jo'),dict(id=2,name='Jo Bell')

    def test_tag_and_combine(self):
        import base64
        from the_networker import chat_people
        jpeg=lambda v:base64.b64encode(b'\xff\xd8\xff'+v+b'\xff\xd9').decode()
        workspace.action(self.host,dict(action='set-icon',person=self.a,jpeg=jpeg(b'first')))
        chat_people.decorate(self.db,[self.a])
        original=self.a['avatar']
        self.host.photo_drafts['x']=(time.monotonic(),'abc',[bytes(512)]*2,None,[jpeg(b'new'),jpeg(b'second')])
        workspace.action(self.host,dict(action='save-photo',token='x',tags=[self.a,self.b],useIcons=True))
        chat_people.decorate(self.db,[self.a,self.b])
        self.assertEqual(self.a['avatar'],original)
        self.assertNotEqual(self.b['avatar'],original)
        self.assertFalse(self.db.execute('SELECT * FROM face_samples').fetchall())
        with self.assertRaises(ValueError):
            workspace.action(self.host,dict(action='combine-contacts',keep=self.b,duplicate=dict(self.a,name='stale')))
        workspace.action(self.host,dict(action='combine-contacts',keep=self.b,duplicate=self.a))
        self.assertEqual(self.db.execute('SELECT count(*) FROM active_contacts').fetchone()[0],1)
        self.assertEqual(chat_people.decorate(self.db,[dict(id=2,name='Jo Bell')])[0]['avatar'],self.b['avatar'])
