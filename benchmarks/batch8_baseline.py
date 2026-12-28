"""Batch 7 image candidate baseline and naive per-delivery capture control."""
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
from contextlib import closing

from network_demon import store, images
from benchmarks.batch7 import save
from benchmarks.batch8_cases import CARDS, PEOPLE, workload


def setup(db):
    for name, employer in PEOPLE:
        save(db, f'{name} works for {employer}.', name, employer=employer)


def stage(db, text):
    with patch.object(images, 'read_image', return_value=(text, hashlib.sha256(text.encode()).hexdigest())):
        return images.stage(db, Path('synthetic.png'))


if __name__ == '__main__':
    with closing(store.connect(':memory:')) as db:
        setup(db)
        results = []
        for text, expected in CARDS:
            item = stage(db, text)
            guess = item['candidates'][0] if not item['ambiguous'] else None
            results.append([expected, guess])
        for event in workload():
            store.capture(db, event['message']['text'])
        print(json.dumps(dict(candidates=results, naive_captures=db.execute(
            'SELECT count(*) FROM notes').fetchone()[0]-len(PEOPLE))))
