import unittest
from the_networker import importer, import_review, store
from tests.test_importer import ImportFixture


class Review(ImportFixture, unittest.TestCase):
    def test_decisions(self):
        file = self.file('apple','BEGIN:VCARD\nFN:Jo Hall\nNOTE:Likes: chess\nEND:VCARD\nBEGIN:VCARD\nFN:Jo Hall\nEND:VCARD')
        importer.run(self.db,[file],True)
        data = import_review.snapshot(self.db)
        claim, = data['claims']
        row, = data['pending']
        import_review.decide(self.db,dict(version=data['version'],id=row['id'],action='link',contact=1))
        decision = dict(version=data['version'],id=claim['id'],action='accept',contact=1)
        with self.assertRaisesRegex(ValueError,'queue changed'):
            import_review.decide(self.db,decision)
        decision['version'] = import_review.snapshot(self.db)['version']
        import_review.decide(self.db,decision)
        self.assertEqual(store.profile(self.db,1)['claims'][0]['value'],'chess')
        self.assertFalse(import_review.snapshot(self.db)['pending'])

    def test_grouped(self):
        apple = self.file('apple','BEGIN:VCARD\nFN:Jo Hall\nEMAIL:jo@example.org\nNOTE:Likes: chess\nEND:VCARD')
        samsung = self.file('samsung',apple[1].read_text())
        importer.run(self.db,[apple,samsung],True)
        snap = import_review.snapshot(self.db)
        claim, = snap['claims']
        self.assertEqual(len(claim['sources']),2)
        import_review.decide(self.db,dict(version=snap['version'],action='accept',id=claim['id'],contact=1))
        importer.run(self.db,[apple,samsung],True)
        self.assertFalse(import_review.snapshot(self.db)['claims'])
        self.assertEqual(len([c for c in store.profile(self.db,1)['claims'] if c['kind']=='likes']),2)

    def test_different_people_and_values(self):
        file = self.file('apple','BEGIN:VCARD\nFN:Jo Hall\nNOTE:Likes: chess\\nLikes: golf\nEND:VCARD\nBEGIN:VCARD\nFN:Sam Day\nNOTE:Likes: chess\nEND:VCARD')
        importer.run(self.db,[file],True)
        self.assertEqual(len(import_review.snapshot(self.db)['claims']),3)
