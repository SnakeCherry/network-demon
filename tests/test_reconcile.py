import json
import unittest
from network_demon import importer
from tests.test_importer import ImportFixture


class Reconcile(ImportFixture, unittest.TestCase):
    def pending(self, name, source='whatsapp', facts=(), clues=()):
        item = dict(name=name, facts=facts, chat_clues=clues, activity={'days':1},
                    observations=[['exchange','WhatsApp','2026-01-01',1,'accepted']])
        self.db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data)
                           VALUES (?,hex(randomblob(16)),0,?)""",(source,json.dumps(item)))
        self.db.commit()

    def test_late_phone_and_linkedin(self):
        self.pending('+447700900123',facts=[['phone','+447700900123']])
        self.pending('Jo Ann Hall','linkedin',[['email','jo@example.org'],['connected_on','2020']])
        files=[self.fixtures()[1]]
        self.assertEqual(importer.run(self.db,files)['counts']['reconciled'],2)
        self.assertEqual(len(list(importer.pending(self.db))),2)
        self.assertEqual(importer.run(self.db,files,True)['awaiting_review'],0)
        self.assertEqual(importer.reconcile(self.db),[])
        self.assertEqual({r[0] for r in self.db.execute('select contact from contact_imports')},{1})

    def test_conflicting_number(self):
        self.pending('Sam King','samsung',[['phone','+447700900123']])
        self.pending('+447700900123',facts=[['phone','+447700900123']])
        self.assertEqual(importer.run(self.db,[self.fixtures()[1]],True)['awaiting_review'],2)

    def test_chat_clues(self):
        self.pending('Jo Hall')
        self.pending('Jo Hall',clues=[['addressed_name','jo','2026-01-01',False]])
        self.pending('Jo Hall',clues=[['self_name','sam','2026-01-01',True]])
        self.db.executemany('insert into contacts(name) values (?)',[('Jo Hall',),('Jo King',)])
        self.assertEqual(importer.reconcile(self.db),[])
        self.db.execute("update contacts set name='Sam King' where id=2")
        self.assertEqual(importer.reconcile(self.db),[(2,1)])
        self.assertEqual(importer.reconcile(self.db),[])
