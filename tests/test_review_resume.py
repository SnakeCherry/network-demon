import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO

from network_demon import __main__, import_review


class SavedReview(unittest.TestCase):
    def test_resume_and_reread(self):
        with tempfile.TemporaryDirectory() as folder:
            live = Path(folder)/'live.db'
            source = Path(folder)/'contacts.csv'
            source.write_text('Name,Organization Name\nJo Hall,Oak\nJo Hall,Pine\nJo Hall,Birch\nJo Hall,Elm\n')
            card = Path(folder)/'contacts.vcf'
            card.write_text('BEGIN:VCARD\nFN:Sam Ray\nNOTE:Likes: chess\\nRole: Editor\nEND:VCARD')
            def serve(db,trial):
                self.assertTrue(trial)
                state = import_review.snapshot(db)
                if not seen:
                    self.assertEqual(len(state['pending']),3)
                    for action in ['new','skip']:
                        import_review.decide(db,dict(id=state['pending'][0]['id'],action=action,
                                                     version=state['version']))
                        state = import_review.snapshot(db)
                    for action in ['accept','reject']:
                        claim = state['claims'][0]
                        import_review.decide(db,dict(id=claim['id'],contact=claim['contact'],
                                                     action=action,version=state['version']))
                        state = import_review.snapshot(db)
                self.assertEqual(len(state['pending']),1)
                self.assertEqual(len(state['contacts']),3)
                self.assertFalse(state['claims'])
                seen.append(state['version'])

            seen = []
            args = ['import-contacts','--trial','--google',str(source),'--apple',str(card)]
            for command in (args,['review-contacts','--trial'],args):
                with patch.object(sys,'argv',['nd','--db',str(live),*command]), \
                        patch.object(import_review,'serve',serve), redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                    __main__.main()
            self.assertEqual(len(seen),3)
            self.assertEqual(len(set(seen)),1)
            self.assertFalse(live.exists())
            self.assertEqual((Path(folder)/'live.db.review.sqlite3').stat().st_mode & 0o077,0)
