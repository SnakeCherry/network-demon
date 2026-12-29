import tempfile
import unittest
import zipfile
from pathlib import Path
from network_demon import importer, store


class Archives(unittest.TestCase):
    def test_linkedin(self):
        db = store.connect(':memory:')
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
