from datetime import date
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from network_demon import study_search,query_model,store,workspace,insights


class Queries(TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall'),('May Bell'),('Lee Lake')")

    def test_model_plan(self):
        q='Which of my contacts are still enrolled at Elm University?'
        p=query_model.Planner()
        self.addCleanup(p.close)
        with patch.object(query_model.intake,'worker'),patch.object(query_model.recaps,'predict') as call:
            call.return_value={'route':'students_now','term':'Elm University'}
            self.assertEqual(query_model.rewrite(q,p.plan(q)),'Who is currently studying at Elm University')
            call.return_value={'route':'students_now','term':'Invented'}
            self.assertEqual(query_model.rewrite(q,p.plan(q)),q)
        for q in ('Who studied at Elm in 2020?', 'What did Jo say about Elm?', 'Search emails for Elm'):
            self.assertEqual(query_model.rewrite(q,('students_now','Elm')),q)

    def test_specific_question_preserves_subject(self):
        text='What does Jo Hall like?'
        self.assertEqual(query_model.rewrite(text,('interest','Jo Hall')),text)

    def test_dated_student(self):
        insights.detail(self.db,1,dict(person='Jo Hall',value='is currently studying at Durham University'))
        insights.detail(self.db,2,dict(person='May Bell',value='studied at Durham University'))
        insights.detail(self.db,3,dict(person='Lee Lake',value='works at Durham University'))
        host=SimpleNamespace(db=self.db,desktop=True,sessions={})
        result=workspace.action(host,dict(action='ask',session='s',question='Who is currently studying at Durham?'))
        self.assertEqual([[m['id'] for m in g['members']] for g in result['groups']],[[1],[2]])
        self.assertIn('claim',result['groups'][0]['members'][0]['ref'])
        other=study_search.search(self.db,'Durham',today=date(date.today().year+2,10,1))
        self.assertTrue(other['answer'].startswith('0 contacts'))
