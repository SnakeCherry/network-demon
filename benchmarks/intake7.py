"""Compare serial intake modes on synthetic Batch 4 images and one macOS voice note."""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from time import perf_counter

from the_networker import store


def main():
    args = argparse.ArgumentParser()
    args.add_argument('projector', type=Path)
    projector = args.parse_args().projector
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        voice = root / 'recap.aiff'
        reference = 'Helen Moss likes pottery.'
        subprocess.run(['say', '-v', 'Samantha', '-o', voice, reference], check=True)
        files = []
        for label in ('card', 'chat'):
            image = root / f'{label}.png'
            subprocess.run(['sips', '-s', 'format', 'png', f'runs/batch4/{label}.tiff',
                            '--out', image], check=True, stdout=subprocess.DEVNULL)
            files.extend(['--image', str(image)])
        for label, extra in [('OCR', []), ('Qwen', ['--projector', str(projector)])]:
            ledger = root / f'{label}.db'
            start = perf_counter()
            subprocess.run([sys.executable, '-m', 'the_networker', '--db', ledger, 'note',
                            '--staged', '--audio', voice, *files, *extra],
                           check=True, stdout=subprocess.DEVNULL, timeout=600)
            seconds = perf_counter()-start
            db = store.connect(ledger)
            text = db.execute('SELECT body FROM notes').fetchone()[0]
            evidence = [json.loads(row[0]) for row in db.execute(
                "SELECT data FROM images WHERE state='pending' ORDER BY id")]
            review = json.loads(db.execute('SELECT data FROM reviews').fetchone()[0])
            assert len(evidence) == 2 and all(x['source_note'] == 1 for x in evidence)
            assert review['actions'] == ['save'] and review['interest'] == 'pottery'
            assert not db.execute('SELECT 1 FROM tasks').fetchone()
            print(json.dumps(dict(reader=label, seconds=round(seconds, 2), transcript=text == reference,
                                  names=sum(x['suggested_name']=='Helen Moss' for x in evidence),
                                  emails=sum(x['emails']==['helen@example.org'] for x in evidence),
                                  phone=evidence[0]['phones']==['+44 7700 900123'],
                                  descriptions=sum(bool(x['description']) for x in evidence))), flush=True)
            db.close()


if __name__ == '__main__':
    main()
