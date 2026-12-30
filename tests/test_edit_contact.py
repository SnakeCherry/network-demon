import unittest
from network_demon import friendships, graph, identity, mobile, store, importer, conversation_store, recaps
from benchmarks.batch7 import save
from tests.test_importer import ImportFixture


class Edit(ImportFixture,unittest.TestCase):
    def test_edit_restore(self):
        importer.run(self.db,self.fixtures(),True)
        save(self.db,'Jo Hall likes swimming.','Jo Hall',who=1,interest='swimming')
        friendships.set_link(self.db,1,2,'Friends')
        with self.db:
            row=self.db.execute("""insert into contact_imports(source,digest,occurrence,data,state,contact)
                values('whatsapp','fixture',0,'{}','attached',1)""")
            conversation_store.save(self.db,row.lastrowid,dict(memories=[dict(day='2026-01-01',line=5,summary='They went swimming.')]))
        identity.edit_contact(self.db,'rename-contact',1,'Jo Hall','Jo Smith')
        self.assertIn('Jo Smith',friendships.query(self.db,'Who knows Ben May?'))
        self.assertEqual(len(recaps.profile(self.db,1)),1)
        with self.assertRaises(ValueError):
            identity.edit_contact(self.db,'delete-contact',1,'Jo Hall')
        identity.edit_contact(self.db,'delete-contact',1,'Jo Smith')
        self.assertNotIn('1',graph.build(self.db)['nodes'])
        self.assertNotIn('Jo Smith',str(mobile.snapshot(self.db)))
        self.assertFalse(list(store.search(self.db,['swimming'])))
        self.assertFalse(recaps.profile(self.db,1))
        importer.run(self.db,self.fixtures(),True)
        self.assertEqual(len(store.network_profiles(self.db)),1)
        identity.edit_contact(self.db,'restore-contact',1,'Jo Smith')
        self.assertIn('Jo Smith',friendships.query(self.db,'Who knows Ben May?'))
        self.assertTrue(list(store.search(self.db,['swimming'])))
        self.assertTrue(recaps.profile(self.db,1))
        self.assertFalse(self.db.execute('pragma foreign_key_check').fetchall())
