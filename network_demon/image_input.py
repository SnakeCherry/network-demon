"""Decode HEIC locally on macOS while retaining the original for evidence hashes."""
from pathlib import Path
import subprocess
import tempfile


def heic(raw):
    return raw[4:8] == b'ftyp' and raw[8:12] in (
        b'heic', b'heix', b'hevc', b'hevx', b'mif1', b'msf1')


def supported(raw):
    return raw.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')) or heic(raw)


def readable(raw):
    if not heic(raw):
        return raw
    try:
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'input.heic'
            output = Path(folder) / 'image.jpg'
            source.write_bytes(raw)
            subprocess.run(['/usr/bin/sips', '-s', 'format', 'jpeg', '-Z', '4096',
                            str(source), '--out', str(output)], check=True,
                           capture_output=True, timeout=30)
            data = output.read_bytes()
            if data.startswith(b'\xff\xd8\xff'):
                return data
    except (OSError, subprocess.SubprocessError):
        pass
    raise ValueError('Could not decode this HEIC on the Mac. Try exporting it as JPEG.')
