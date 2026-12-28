import unittest
from network_demon import importer, import_review, store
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
