from collections import OrderedDict
from threading import RLock
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from the_networker import (chat_capture, event_context, lookup, mobile, profile_details,
                           query_model, store, workspace)


class MeetingRecall(TestCase):
    def setUp(self):
        db=self.db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Jo Lake'),('Sam West'),('Lee Chen')")
        self.host=SimpleNamespace(desktop=True,db=db,planner=Mock(),lock=RLock(),captures=OrderedDict(),sessions={})

    def memory(self,person,value,speaker=1):
        with self.db:
            event=self.db.execute("INSERT INTO shared_events(value,quote,speaker) VALUES (?,?,?)",
                                  (value,value,speaker)).lastrowid
            self.db.execute('INSERT INTO event_members VALUES (?,?)',(event,person))
        return event

    def lookup(self,question):
        result=workspace.action(self.host,dict(action='ask',question=question,session='chat'))
        return {p['name']:p['entries'] for p in result['rows']}

    def test_existing_memories_without_index_and_versioned_local_backfill(self):
        self.memory(1,'We met at RiverCon, a hackathon hosted by Bay University')
        self.memory(2,'We met at RiverCon')
        self.memory(2,'We attended Old Mill School together')
        self.memory(3,'We met at RiverCon',speaker=0)
        self.memory(3,'We discussed RiverCon')
        self.assertEqual(set(self.lookup('Who did i meet at RiverCon?')),{'Jo Lake','Sam West'})
        self.host.planner.predict.return_value=dict(contexts=[
            dict(number=1,kind='other',place=''),dict(number=2,kind='education',place='Old Mill School'),
            dict(number=3,kind='met',place='RiverCon'),dict(number=4,kind='met',place='RiverCon')])
        self.assertEqual(event_context.index(self.host),4)
        self.assertEqual(event_context.index(self.host),0)
        self.host.planner.predict.assert_called_once()
        q=query_model.rewrite('Which people did I get to know through River Con?',('meeting','River Con'))
        people=self.lookup(q)
        self.assertEqual(set(people),{'Jo Lake','Sam West'})
        self.assertIn('hosted by',people['Jo Lake'][0]['fromMemory'])
        self.assertEqual(self.lookup('Where did I meet Jo Lake?')['Jo Lake'][0]['value'],'RiverCon')
        self.assertEqual(set(self.lookup('Who attended Old Mill School?')),{'Sam West'})
        self.assertFalse(lookup.find(self.db,'Who studied at Bay University?'))
        self.assertFalse(lookup.find(self.db,'Who works at Bay University?'))
        self.assertNotIn('RiverCon',str(mobile.snapshot(self.db)))
        self.assertNotIn('Old Mill School',str(mobile.snapshot(self.db)))
        with self.db:
            self.db.execute("UPDATE shared_events SET value='We met at SeaCon',version=version+1 WHERE id=1")
        self.assertEqual(set(self.lookup(q)),{'Sam West'})
        self.assertEqual(set(self.lookup('Who did I meet at SeaCon?')),{'Jo Lake'})
        with self.db:
            self.db.execute('DELETE FROM shared_events WHERE id=2')
        self.assertFalse(self.lookup(q))

    def test_rejects_fabricated_or_cross_event_places_and_stale_review(self):
        self.assertTrue(lookup.same_place('OverTheHill',['Over The Hill?']))
        self.assertFalse(lookup.same_place('OverHill',['Over The Hill?']))
        self.host.planner.predict.return_value=dict(contexts=[
            dict(number=1,kind='met',place='North'),dict(number=2,kind='met',place='South'),
            dict(number=3,kind='met',place='East')])
        self.assertFalse(event_context.classify(self.host.planner,['We met at South','We met at North']))
        self.memory(3,'We met at Homecoming')
        def concurrent_edit(*args):
            with self.db:
                self.db.execute("UPDATE shared_events SET value='We discussed the event',version=2")
            return dict(contexts=[dict(number=1,kind='met',place='Homecoming')])
        self.host.planner.predict.side_effect=concurrent_edit
        self.assertEqual(event_context.index(self.host),0)
        self.assertFalse(self.lookup('Who did I meet at Homecoming?'))

    def test_review_before_saving_and_correct_only_the_source(self):
        item=dict(text='I bumped into Jo at Lake Days',session='chat')
        change=dict(kind='memory',value='We first crossed paths at Lake Days',people=['Me','Jo'],inferred=False)
        review=chat_capture.interpret(self.host,item,personal=dict(intent='add',changes=[change]))
        self.host.planner.predict.return_value=dict(contexts=[dict(number=1,kind='met',place='Lake Days')])
        event_context.prepare(self.host,item,review)
        self.assertEqual(review['changes'][0]['context'],dict(kind='met',place='Lake Days'))
        self.assertFalse(self.lookup('Who did I meet at Lake Days?'))
        chat_capture.save(self.host,dict(session='chat',token=review['token'],selected=[0]))
        result=self.lookup('Who did I meet at Lake Days?')['Jo Lake'][0]
        with self.assertRaises(ValueError):
            profile_details.change(self.db,1,dict(person='Jo Lake',old='Lake Days',ref=result['ref'],
                                                  kind='met',replacement='Overlook'))
        self.assertNotIn('Lake Days',str(mobile.snapshot(self.db)))
