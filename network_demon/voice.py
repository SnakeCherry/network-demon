"""Offline transcription of a local recording using whisper.cpp."""
import subprocess
import tempfile
from pathlib import Path


def transcribe(audio, model):
    if not audio.is_file() or not model.is_file():
        raise ValueError("Provide a recording and a local whisper.cpp model")
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory) / "speech"
        wav = base.with_suffix(".wav")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                        "-i", audio.resolve(), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", wav],
                       check=True, timeout=180)
        subprocess.run(["whisper-cli", "-m", model.resolve(), "-f", wav, "-otxt", "-of", base],
                       check=True, stdout=subprocess.DEVNULL, timeout=600)
        return base.with_suffix(".txt").read_text().strip()
