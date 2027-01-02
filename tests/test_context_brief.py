import unittest
from unittest.mock import Mock
from the_networker import context_brief as brief


def turn(text,receipt=1):
    return dict(quote=text,source='WhatsApp',day='',receipt=receipt,speaker='Contact')


def entry(kind,*refs):
    return dict(kind=kind,refs=list(refs),text='A short update')


class Brief(unittest.TestCase):
    def test_validate_support(self):
        planner=Mock()
        planner.predict.return_value=dict(items=[entry('Change',1),entry('Summary',9),
            entry('Resolved',1,2),entry('Possible follow-up',3),entry('Possible follow-up',1)])
        turns=[turn("I'll send the file"),turn("I haven't sent it"),turn('I love sailing')]
        self.assertEqual([i['kind'] for i in brief.summarise(planner,turns)],['Summary','Possible follow-up'])
        turns[1]=turn('Sent the file!')
        self.assertEqual(brief.summarise(planner,turns)[0]['kind'],'Resolved')
        turns[1]['receipt']=2
        self.assertEqual(brief.summarise(planner,turns)[0]['kind'],'Summary')

    def test_cross_window_refs(self):
        planner=Mock()
        planner.predict.side_effect=[dict(items=[entry('Summary',1)]),dict(items=[entry('Change',1,4)])]
        turns=[turn('a'*900) for i in range(4)]
        items=brief.summarise(planner,turns)
        self.assertEqual(items[0]['evidence'],[turns[0],turns[3]])
        self.assertEqual(planner.predict.call_args.args[1]['earlier'][0]['refs'],[1])

    def test_unavailable(self):
        planner=Mock()
        planner.predict.return_value=None
        with self.assertRaises(ValueError):
            brief.summarise(planner,[turn('Hello')])
