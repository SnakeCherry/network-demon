import unittest
from the_networker import contact_cleanup as cleanup, store, identity


class Cleanup(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        names=['Apple (中国大陆)','Reception','22 Hill Road','Jane (Apple)','Apple Smith',
               '张伟','+447700900001','JAY','Sam','Three']
        with self.db:
            self.db.executemany('insert into contacts(name) values (?)',[(n,) for n in names])
            self.db.execute("""insert into claims(contact,kind,value,quote,source,stamp,state)
                values(9,'email','drive-shares-noreply@example.org','','test','','accepted')""")

    def test_keep_delete_restore(self):
        rows=cleanup.scan(self.db)
        self.assertEqual({r['id'] for r in rows},{1,2,3,9,10})
        cleanup.decide(self.db,'cleanup-keep',rows[:1])
        self.assertEqual(len(store.network_profiles(self.db)),10)
        cleanup.decide(self.db,'cleanup-delete',rows[1:3])
        self.assertEqual(len(store.network_profiles(self.db)),8)
        self.assertEqual(len(cleanup.scan(self.db)),2)
        row=rows[1]
        identity.edit_contact(self.db,'restore-contact',row['id'],row['name'])
        self.assertEqual(len(store.network_profiles(self.db)),9)

    def test_recheck(self):
        rows=cleanup.scan(self.db)
        identity.edit_contact(self.db,'rename-contact',2,'Reception','Sam Bell')
        for choice in [rows,[rows[0],rows[0]],[],[dict(id=6,stamp='bad')]]:
            with self.assertRaises(ValueError):
                cleanup.decide(self.db,'cleanup-delete',choice)
        self.assertEqual(len(store.network_profiles(self.db)),10)
