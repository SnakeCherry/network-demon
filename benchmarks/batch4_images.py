"""Run swift benchmarks/cards.swift first."""
import json
from pathlib import Path

from network_demon import images, store

db = store.connect(':memory:')
db.execute("INSERT INTO contacts(name) VALUES ('Helen Moss'),('Helen Moss')")
for kind in ('card', 'chat'):
    result = images.stage(db, Path(f'runs/batch4/{kind}.tiff'))
    print(json.dumps(dict(kind=kind, name=result['suggested_name'], candidates=result['candidates'],
                          emails=result['emails'], phones=result['phones'], text=result['text'])))
    assert not store.profile(db, 1)['images']
    images.review(db, result['image'], 2, 'Helen Moss')
    assert not store.profile(db, 1)['images']
    assert not db.execute('SELECT * FROM tasks').fetchall()
