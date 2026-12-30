import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from network_demon.voice import transcribe


class Voice(unittest.TestCase):
    def test_private_temporary_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp)/"test recording.m4a"
            model = Path(tmp)/"model.bin"
            audio.touch()
            model.touch()

            def run(args, **kwargs):
                if args[0] == "ffmpeg":
                    self.assertEqual(args[args.index("-segment_time")+1], "300")
                    for n in (1,0):
                        Path(str(args[-1]) % n).touch()
                elif args[0] == "whisper-cli":
                    args[-1].with_suffix(".txt").write_text(" Met Jon.\n" if args[-1].name.endswith("0") else "Then Sam.")

            with patch("network_demon.voice.subprocess.run", side_effect=run) as mock:
                self.assertEqual(transcribe(audio, model), "Met Jon.\nThen Sam.")
                self.assertEqual(mock.call_count, 3)
                self.assertFalse(mock.call_args.args[0][-1].parent.exists())
