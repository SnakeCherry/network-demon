import unittest
from the_networker import store,network_search,temporal_graph


class TemporalGraph(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall'),('Alex')")

    def ask(self, question):
        return network_search.search(self.db,network_search.intent(question))

    def test_revision_and_deletion(self):
        db = self.db
        db.execute("INSERT INTO friendships(a,b,weight) VALUES(1,2,2)")
        db.execute("UPDATE evidence_versions SET recorded_at='2020-01-01T00:00:00.000Z'")
        db.execute("UPDATE friendships SET weight=1")
        self.assertEqual(self.ask('Show timeline for Jo')['rows'][0]['hits'][0]['text'],'Acquaintances — Alex')
        q = 'What did I know about Jo as of 2020-01-02?'
        self.assertEqual(self.ask(q)['rows'][0]['hits'][0]['text'],'Friends — Alex')
        db.execute("INSERT INTO deleted_contacts(contact) VALUES(2)")
        self.assertFalse(self.ask(q)['rows'])
        self.assertIn('No database history',self.ask(q.replace('2020','2019'))['answer'])

    def test_pending_receipt_and_relink(self):
        db = self.db
        db.execute("INSERT INTO contact_imports(source,digest,occurrence,data) VALUES('sent-mail','a',0,'{}')")
        db.execute("INSERT INTO mail_messages VALUES('m','2020-03-01','Subject','body','','',0)")
        db.execute("INSERT INTO mail_recipients VALUES(1,'m')")
        q = 'Who did I email in 2020-03?'
        self.assertFalse(self.ask(q)['rows'])
        for person in (1,2):
            db.execute("UPDATE contact_imports SET state='attached',contact=?",(person,))
            result = self.ask(q)
            self.assertEqual(result['trace']['ids'],[person])
            self.assertNotIn('body',str(result))
            self.assertEqual(result['rows'][0]['hits'][0]['ref'].count('E'),3)

    def test_corrected_period(self):
        db = self.db
        db.execute("INSERT INTO notes(body,contact) VALUES('Jo Hall studied at Oak from 2010 to 2012',1)")
        db.execute("INSERT INTO reviews VALUES(1,'{}','accepted')")
        db.execute("INSERT INTO corrections(note,kind,old,new) VALUES(1,'education','Oak','Pine')")
        edge = temporal_graph.snapshot(db)[1][1][0]
        self.assertEqual((edge['value'],edge['valid_from'],edge['valid_to']),('Pine','2010','2012'))
        self.assertEqual(len(edge['evidence']),3)
