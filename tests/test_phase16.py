import tempfile
import unittest
import zipfile
from pathlib import Path
from network_demon import importer, store


class Archives(unittest.TestCase):
    def test_linkedin(self):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'export.zip.zip'
            with zipfile.ZipFile(path,'w') as archive:
                archive.writestr('other.csv','ignore')
                archive.writestr('nested/Connections.csv',
                    'Notes:\nFirst Name,Last Name,URL,Connected On\nJo,Oak,https://linkedin.com/in/jo,01 Jan 2020')
            files = [('linkedin',path)]
            self.assertEqual(importer.run(db, files)['people'],1)
            importer.run(db,files,True)
            self.assertEqual(importer.run(db,files,True)['counts'],{'rows':1,'repeated':1})
            self.assertEqual({r[0] for r in db.execute('select kind from claims')},{'website','connected_on'})
            with zipfile.ZipFile(path,'a') as archive:
                archive.writestr('Connections.csv','ambiguous')
            with self.assertRaises(ValueError):
                importer.run(db,files,True)


class Chats(unittest.TestCase):
    def chat(self, extra=''):
        import io
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as z:
            z.writestr('chat.md','# WhatsApp Chat Export: Jo\nI love music')
            z.writestr('chat.txt','''[10/27/26, 9:57:07 AM] Me: I work at Oak.
[10/27/26, 9:58:07 AM] Jo: I love tennis.
[10/27/26, 9:59:07 AM] Jo: PRIVATE_SENTINEL my friend plays rugby
[10/28/26, 9:59:07 AM] Jo: rugby?
[10/28/26, 9:59:07 AM] Jo: He said "I work at Oak."
'''+extra)
        return raw.getvalue()

    def test_chat(self):
        from network_demon import whatsapp, mobile, import_review, enrichment
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("insert into contacts(name) values ('Jo'),('Sam')")
        db.commit()
        raw=self.chat()
        preview=whatsapp.ingest(db,raw,1)
        self.assertEqual(db.execute('select count(*) from claims').fetchone()[0],0)
        with self.assertRaises(ValueError):
            whatsapp.ingest(db,raw,2,preview['confirmation'])
        result=whatsapp.ingest(db,raw,1,preview['confirmation'])
        self.assertEqual(result['counts']['pending'],1)
        people=mobile.snapshot(db)
        self.assertEqual({e['value'] for e in people['people'][0]['entries']},{'tennis','Tennis','Rugby'})
        review=import_review.snapshot(db)
        self.assertNotIn('PRIVATE_SENTINEL',str((people,review)))
        claim=review['claims'][0]
        enrichment.review(db,claim['id'],'reject',contact=1)
        self.assertEqual(whatsapp.ingest(db,raw,1,preview['confirmation'])['counts'],{'repeated':4})
        self.assertFalse(import_review.snapshot(db)['claims'])
        with self.assertRaises(ValueError):
            whatsapp.parse(self.chat('[10/28/26, 9:59:07 AM] Max: Hi'))

    def test_school_org(self):
        from network_demon import contact_rules
        item=dict(name='Jo', facts=[('affiliation','College - CITY'),('affiliation','Oak')])
        contact_rules.prepare(item,dict(education={'College - City':['College','University']}))
        self.assertEqual(item['facts'],[('affiliation','Oak')])
        self.assertEqual(item['education'],['College','University'])

    def test_updated_preferences(self):
        from network_demon import whatsapp,lookup
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("insert into contacts(name) values ('Jo')")
        db.commit()
        for extra,expected in [('',True),('[10/29/26, 9:59:07 AM] Jo: I no longer play tennis.',False),
                               ('[10/30/26, 9:59:07 AM] Jo: I love tennis.',True)]:
            raw=self.chat(extra)
            whatsapp.ingest(db,raw,1,whatsapp.ingest(db,raw,1)['confirmation'])
            self.assertEqual(any(e['kind']=='likes' for e in lookup.describe(db,1)['entries']),expected)
        facts=whatsapp.extract([('2026-01-01',1,'I have an internship rejection')])
        self.assertNotIn(('work','Internship reported'),facts)

    def test_batch_preserves_sender_review(self):
        from network_demon import whatsapp,mobile
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'person.zip'
            p.write_bytes(self.chat())
            self.assertEqual(whatsapp.stage_batch(db,[p],'City'),{'pending':1})
            row=next(importer.pending(db))
            self.assertNotIn('PRIVATE_SENTINEL',str(row))
            importer.resolve(db,row['id'])
            self.assertEqual(whatsapp.stage_batch(db,[p],'City'),{'repeated':1})
            entries=mobile.snapshot(db)['people'][0]['entries']
            self.assertIn(('relationship','City'),[(e['kind'],e['value']) for e in entries])
            self.assertIn(('exchange','WhatsApp'),[(e['kind'],e['value']) for e in entries])
