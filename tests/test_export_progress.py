import tempfile
from pathlib import Path
from unittest import TestCase
from the_networker.export_progress import Run,dashboard


class Progress(TestCase):
    def test_resume_scoped_and_verified(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            def start(profile='one'):
                return Run('WhatsApp',root,profile,root=root)
            job=start()
            path=root/'chat.zip'
            path.write_bytes(b'example')
            job.saved('a',path)
            job.finish(False,dict(linked=1))
            self.assertEqual(dashboard(root)['WhatsApp']['state'],'Interrupted')
            self.assertFalse(start('two').paths)
            self.assertEqual(start().paths,[path])
            path.write_bytes(b'changed')
            self.assertFalse(start().paths)
            job=start()
            job.saved('a',path)
            job.finish(True,dict(duplicates=1))
            self.assertFalse(start().paths)
