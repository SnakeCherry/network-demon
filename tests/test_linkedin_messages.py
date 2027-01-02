import unittest
from the_networker import importer,store,linkedin_messages as messages


class MessageImport(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall'),('Lee Bell'),('Lee Bell')")
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,stamp,source,state)
                VALUES(3,'website','https://linkedin.com/in/lee','','','test','accepted')""")
        self.index=importer.Index(self.db)

    def send(self,thread='a',name='Jo Hall',profile='',**kwargs):
        data=dict(thread=thread,name=name,profile=profile,messages=['Private sentence about tennis'])
        data.update(kwargs)
        return messages.import_thread(self.db,self.index,data)

    def test_name_match_replay_and_extension(self):
        self.assertEqual(self.send(),'linked')
        self.assertEqual(self.send(),'duplicates')
        self.assertEqual(self.send(messages=['Private sentence about tennis','Python']),'linked')
        row,=self.db.execute("SELECT contact,value FROM claims WHERE kind='discussion'")
        self.assertEqual(row[0],1)
        self.assertIn('Software development',row[1])
        self.assertNotIn('Private sentence',row[1])
        self.assertNotIn('Private sentence',self.db.execute('SELECT data FROM contact_imports').fetchone()[0])

    def test_namesakes_and_conflicting_header(self):
        url='https://www.linkedin.com/in/lee/?foo=1'
        self.assertEqual(self.send('b','Lee Bell'),'pending')
        self.assertEqual(self.send('c','Lee Bell',url),'linked')
        self.assertEqual(self.send('d','Jo Hall',url),'pending')
        self.assertEqual(self.send('e','Jo'),'pending')
        self.assertEqual(self.send('f',group=True),'groups')
        self.assertEqual(self.db.execute("SELECT contact FROM claims WHERE kind='discussion'").fetchone()[0],3)
        importer.resolve(self.db,1,2)
        self.assertTrue(self.db.execute("SELECT id FROM claims WHERE kind='discussion' AND contact=2").fetchone())

    def test_headline_changes_without_new_messages(self):
        self.assertEqual(self.send(headline='Student, Club President'),'linked')
        self.assertEqual(self.send(headline='Active now'),'duplicates')
        self.assertEqual(self.send(headline='Club  Adviser'),'linked')
        self.assertEqual(self.send(),'duplicates')
        row,=self.db.execute("SELECT contact,value FROM claims WHERE kind='detail'")
        self.assertEqual(tuple(row),(1,'LinkedIn headline · Club Adviser'))

    def test_headline_waits_for_review(self):
        self.assertEqual(self.send(name='Lee Bell',headline='Student'),'pending')
        self.assertFalse(self.db.execute("SELECT 1 FROM claims WHERE kind='detail'").fetchone())
        importer.resolve(self.db,1,2)
        row,=self.db.execute("SELECT contact,quote FROM claims WHERE kind='detail'")
        self.assertEqual(tuple(row),(2,'Student'))
