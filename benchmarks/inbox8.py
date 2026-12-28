"""Replay fictional Telegram updates with real local audio, OCR and interpretation."""
import json
import subprocess
import tempfile
from pathlib import Path
from time import perf_counter
from unittest.mock import Mock

from benchmarks.batch8_cases import workload
from network_demon import inbox, store, telegram
from tests.test_telegram import media


def run():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        audio = root / 'voice.ogg'
        subprocess.run(['ffmpeg', '-v', 'error', '-i', 'runs/b7.aiff', '-c:a', 'libopus', audio], check=True)
        files = {'1': audio.read_bytes(), '2': Path('runs/card7.png').read_bytes(),
                 '3': Path('runs/chat7.png').read_bytes()}
        bot = Mock(id=88)
        bot.download.side_effect = files.get
        start = perf_counter()
        db = store.connect(root/'demo.db')
        events = [media(1)]
        for i in (2,3):
            photo = media(i, 'document', 1)
            photo['message']['document']['mime_type'] = 'image/png'
            events.append(photo)
        for event in events*2:
            telegram.receive(db, bot, 41, event)
        db.close()
        db = store.connect(root/'demo.db')
        status = inbox.drain(db)
        assert all(item['state']=='review' for item in status), status
        assert not inbox.drain(db)
        review = json.loads(db.execute('SELECT data FROM reviews').fetchone()[0])
        photos = [json.loads(r[0]) for r in db.execute('SELECT data FROM images')]
        assert len(photos)==2 and all(p['source_note']==1 for p in photos)
        assert review['actions']==['save'] and review['interest']=='pottery'
        assert not db.execute('SELECT id FROM tasks').fetchone()
        print(json.dumps(dict(seconds=round(perf_counter()-start,2), deliveries=6,
                              downloads=bot.download.call_count, photos=len(photos), reviews=1)))
        db.close()
        db = store.connect(root/'load.db')
        start = perf_counter()
        for event in workload():
            telegram.receive(db, bot, 41, event)
        inbox.drain(db, capture_only=True)
        count = db.execute('SELECT count(*) FROM notes').fetchone()[0]
        assert count == 100
        print(json.dumps(dict(seconds=round(perf_counter()-start,3), deliveries=len(workload()),
                              captures=count)))
        db.close()


if __name__ == '__main__':
    run()
