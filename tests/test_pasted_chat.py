from unittest import TestCase
from unittest.mock import Mock, patch
from collections import OrderedDict
from types import SimpleNamespace
from threading import RLock

from the_networker import pasted_chat, chat_people, store, ingest


@patch.object(chat_people,'owner',return_value=('Pat Lee',{'pat','pat lee'}))
class PasteTest(TestCase):
    def test_missing_label_and_uncertain_reply(self,owner):
        model=Mock()
        model.predict.return_value=dict(conversation=True,turns=[
            dict(speaker='Pat',certain=True,quote='Hi Jo, it’s Pat.'),
            dict(speaker='Jo',certain=False,quote='Let’s talk.'),
            dict(speaker='Invented',certain=True,quote='Tomorrow?')])
        turns=pasted_chat.attribute(model,'Hi Jo, it’s Pat.\nLet’s talk.\nTomorrow?')['turns']
        self.assertEqual([t['speaker'] for t in turns],['You','',''])

    def test_no_generated_quotes(self,owner):
        model=Mock()
        model.predict.side_effect=[dict(conversation=True,turns=[
            dict(speaker='Jo',certain=True,quote='We agreed.')]),dict(authors=['Jo','You'])]
        result=pasted_chat.attribute(model,'Jo: Lunch?\nMaybe')
        self.assertTrue(result['check'])
        self.assertEqual(result['turns'][1],dict(speaker='You',quote='Maybe'))

    def test_normal_question(self,owner):
        model=Mock()
        model.predict.return_value=dict(conversation=False,turns=[])
        self.assertTrue(pasted_chat.attribute(model,'Who is Jo?')['ordinary'])

    def test_approval(self,owner):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES('Jo Lake')")
        host=SimpleNamespace(db=db,planner=Mock(),lock=RLock(),import_drafts=OrderedDict())
        host.planner.predict.return_value=dict(summary='Jo proposed lunch.')
        turns=[dict(speaker='Jo Lake',quote='Lunch at the station?'),dict(speaker='You',quote='Maybe.')]
        with self.assertRaises(ValueError):
            pasted_chat.recap(host,[dict(speaker='',quote='Lunch?')])
        draft=pasted_chat.recap(host,turns,True)
        self.assertFalse(store.profile(db,1)['claims'])
        ingest.save(host,dict(token=draft['token'],selected=[dict(index=0,ids=[1],value='Jo proposed lunch.')]))
        claim,=store.profile(db,1)['claims']
        self.assertIn('LinkedIn',claim['quote'])
        self.assertNotIn('station',str(claim))
