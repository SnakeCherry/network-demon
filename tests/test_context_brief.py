import unittest
from unittest.mock import Mock
from the_networker import context_brief as brief


def turn(text,receipt=1):
    return dict(quote=text,source='WhatsApp',day='',receipt=receipt,speaker='Contact')


def entry(kind,*refs):
    return dict(kind=kind,refs=list(refs),text='file sailing example')


class Brief(unittest.TestCase):
    def test_validate_support(self):
        planner=Mock()
        planner.predict.return_value=dict(items=[entry('Change',1),entry('Summary',9),
            entry('Resolved',1,2),entry('Possible follow-up',3),entry('Possible follow-up',1)])
        turns=[turn("I'll send the file"),turn("I haven't sent it"),turn('I love sailing')]
        self.assertEqual([i['kind'] for i in brief.summarise(planner,turns)],['Possible follow-up','Summary'])
        turns[1]=turn('Sent the file!')
        self.assertEqual(brief.summarise(planner,turns)[0]['kind'],'Resolved')
        turns[1]['receipt']=2
        self.assertEqual(brief.summarise(planner,turns)[0]['kind'],'Possible follow-up')

    def test_cross_window_refs(self):
        planner=Mock()
        planner.predict.side_effect=[dict(items=[entry('Summary',1)]),dict(items=[entry('Change',1,4)])]
        turns=[turn('example '+'a'*890) for i in range(4)]
        items=brief.summarise(planner,turns)
        self.assertEqual(items[0]['evidence'],[turns[0],turns[3]])
        self.assertEqual(planner.predict.call_args.args[1]['earlier'][0]['refs'],[1])

    def test_unavailable(self):
        planner=Mock()
        planner.predict.return_value=None
        with self.assertRaises(ValueError):
            brief.summarise(planner,[turn('Hello')])

    def test_only_literal_contact_facts_queued_once(self):
        from the_networker import store
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("INSERT INTO contacts(name) VALUES('Test Person')")
        rows=[dict(turn(q),line=i) for i,q in enumerate(['I love hiking','I work at Elm','I love hiking','I work at Elm?'])]
        rows[1]['speaker']='You'
        self.assertEqual(brief.stage(db,1,rows),1)
        self.assertEqual(brief.stage(db,1,rows),0)
        self.assertEqual(tuple(db.execute('SELECT state,kind,value FROM claims').fetchone()),('pending','likes','hiking'))

    def test_prompt_leak_dropped(self):
        planner=Mock()
        planner.predict.return_value=dict(items=[dict(kind='Change',refs=[1,2],text='You applied to and started working at X.')])
        result=brief.summarise(planner,[turn('I like tennis'),turn('I will send the slides')])
        self.assertEqual(result[0]['kind'],'Possible follow-up')
        self.assertNotIn('working',result[0]['text'])

    def test_no_invented_completion_or_reversed_speaker(self):
        planner=Mock()
        planner.predict.return_value=dict(items=[dict(kind='Change',refs=[1,2],text='You sent the slides.')])
        result=brief.summarise(planner,[turn('I like tennis'),turn('I will send the slides')])
        self.assertEqual(result[0]['kind'],'Possible follow-up')
        self.assertEqual(result[0]['text'],'Contact · I will send the slides')
