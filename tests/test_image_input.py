import base64
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

from the_networker import image_input, mobile


class ImageInput(unittest.TestCase):
    def test_video_is_not_a_photo(self):
        self.assertFalse(image_input.supported(b'\0\0\0\x18ftypmp42'))

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS HEIC codec')
    def test_heic_chat_upload(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'image.HEIC'
            icon = Path(__file__).resolve().parents[1] / 'mobile/icon.png'
            subprocess.run(['/usr/bin/sips', '-s', 'format', 'heic', str(icon),
                            '--out', str(path)], capture_output=True, check=True)
            raw = path.read_bytes()
        item = dict(id=str(uuid.uuid4()), sent=1, kind='image',
                    data=base64.b64encode(raw).decode())
        self.assertEqual(mobile.decode(item)[-1], raw)
        self.assertTrue(image_input.readable(raw).startswith(b'\xff\xd8\xff'))
