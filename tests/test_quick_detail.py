import unittest
from the_networker import store,insights,workplace,conversation


class QuickDetail(unittest.TestCase):
    def test_profile(self):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall')")
        for value in ['runs Example Society','studies at Durham University','Always brings biscuits']:
            insights.detail(db,1,dict(person='Jo Hall',value=value))
        self.assertIsNone(workplace.durham_default(db,1))
        self.assertEqual(dict(db.execute('SELECT kind,value FROM claims')),dict(
            role='runs Example Society',education='Durham University',
            employer='Durham University',detail='Always brings biscuits'))
        self.assertEqual(conversation.Session(db).answer('Who runs Example Society?')[1],1)
        with self.assertRaises(ValueError):
            insights.detail(db,1,dict(person='Wrong name',value='likes tennis'))

    def test_conflict(self):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall')")
        for value in ['works at Example','studies at Durham University']:
            insights.detail(db,1,dict(person='Jo Hall',value=value))
        self.assertEqual(db.execute("SELECT state FROM claims WHERE source='import:durham-default'").fetchone()[0],'pending')
