"""Offline transcription of a local recording using whisper.cpp."""
import subprocess
import tempfile
import threading
from pathlib import Path

_TRANSCRIPTION = threading.Lock()


def transcribe(audio, model):
    if not audio.is_file() or not model.is_file():
        raise ValueError("Provide a recording and a local whisper.cpp model")
    # One local model at a time, with bounded input per inference.
    with _TRANSCRIPTION, tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                        "-i", audio.resolve(), "-map", "0:a:0", "-ar", "16000", "-ac", "1",
                        # Keep a pause but avoid hallucinated speech during long digital silence.
                        "-af", "silenceremove=stop_periods=-1:stop_duration=3:stop_silence=1:stop_threshold=-80dB:detection=peak",
                        "-c:a", "pcm_s16le", "-f", "segment", "-segment_time", "300",
                        "-reset_timestamps", "1", folder / "speech-%09d.wav"], check=True)
        parts = []
        for wav in sorted(folder.glob("speech-*.wav")):
            base = wav.with_suffix("")
            subprocess.run(["whisper-cli", "-m", model.resolve(), "-f", wav, "-otxt", "-of", base],
                           check=True, stdout=subprocess.DEVNULL, timeout=600)
            parts.append(base.with_suffix(".txt").read_text().strip())
            wav.unlink()
        return "\n".join(filter(None, parts))


def record(seconds, model, device=0):
    """Record only the explicitly requested window from a macOS audio input."""
    if not 1 <= seconds <= 300 or device < 0:
        raise ValueError("Choose 1–300 seconds and a nonnegative audio input index")
    if not model.is_file():
        raise ValueError("Provide an installed Whisper model before recording")
    with tempfile.TemporaryDirectory() as directory:
        audio = Path(directory) / "recap.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "avfoundation",
                        "-i", f":{device}", "-t", str(seconds), "-ar", "16000", "-ac", "1",
                        "-c:a", "pcm_s16le", audio], check=True, timeout=seconds + 30)
        return transcribe(audio, model)
