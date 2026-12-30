"""Local processing is independent of the network receiver."""
import hashlib
import http.client
import json
import subprocess
import tempfile
import time
from pathlib import Path

from . import images, intake, store, voice


def _parent(db, row):
    parent = db.execute("""SELECT note FROM tg_inbox WHERE bot=? AND chat=? AND message=?
                           AND kind IN ('text','voice')""",
                        (row['bot'], row['chat'], row['reply'])).fetchone()
    return parent['note'] if parent else None


def bind_replies(db):
    # A photo may have arrived before its parent. Only fill missing context on pending images.
    with db:
        db.execute('BEGIN IMMEDIATE')
        for row in db.execute("""SELECT t.*,i.data FROM tg_inbox t JOIN images i ON i.id=t.image
                                 WHERE t.reply IS NOT NULL AND i.state='pending'
                                 AND json_extract(i.data,'$.source_note') IS NULL"""):
            note = _parent(db, row)
            if note:
                db.execute("UPDATE images SET data=json_set(data,'$.source_note',?) WHERE id=?",
                           (note,row['image']))


def process(db, row, projector=None, capture_only=False):
    key, note = row['id'], row['note']
    if note is None:
        with tempfile.TemporaryDirectory() as folder:
            if row['kind'] != 'text':
                raw = row['payload']
                if not raw or hashlib.sha256(raw).hexdigest() != row['digest']:
                    raise ValueError('Attachment digest mismatch')
                ext = '.ogg' if row['kind'] == 'voice' else ('.png' if raw.startswith(b'\x89PNG') else '.jpg')
                path = Path(folder) / ('media' + ext)
                path.write_bytes(raw)
            if row['kind'] == 'image':
                reading = None
                if projector:
                    with intake.worker(intake.VISION, projector) as worker:
                        reading = intake.vision(worker, path)
                images.stage(db, path, note=_parent(db, row), reading=reading, inbox=key)
                return
            if row['kind'] == 'voice':
                model = intake.TURBO if intake.TURBO.is_file() else intake.CACHE / 'whisper-models/ggml-base.bin'
                body = voice.transcribe(path, model)
            else:
                body = row['body']
            note = store.capture(db, body, inbox=key)
    if not db.execute('SELECT 1 FROM reviews WHERE note=?', (note,)).fetchone():
        if capture_only:
            return
        intake.interpret(db, note)
    with db:
        db.execute("UPDATE tg_inbox SET state='review',error=NULL WHERE id=?", (key,))


def drain(db, projector=None, capture_only=False):
    results = []
    keys = [r[0] for r in db.execute("""SELECT id FROM tg_inbox WHERE state IN ('queued','captured')
                                      ORDER BY kind='image',sent,id""")]
    for key in keys:
        row = db.execute("SELECT * FROM tg_inbox WHERE id=?", (key,)).fetchone()
        try:
            process(db, row, projector, capture_only)
        except (ValueError, OSError, subprocess.SubprocessError, http.client.HTTPException) as exc:
            with db:
                db.execute("""UPDATE tg_inbox SET state='failed',error=? WHERE id=?
                              AND state IN ('queued','captured')""", (type(exc).__name__,key))
        results.append(dict(db.execute('SELECT id,state,note,image,error FROM tg_inbox WHERE id=?',
                                       (key,)).fetchone()))
    bind_replies(db)
    return results


def decide(db, key, retry):
    with db:
        if retry:
            changed = db.execute("""UPDATE tg_inbox SET error=NULL,
                                  state=CASE WHEN note IS NULL THEN 'queued' ELSE 'captured' END
                                  WHERE id=? AND state IN ('duplicate','failed')""", (key,))
        else:
            changed = db.execute("""UPDATE tg_inbox SET state='dismissed' WHERE id=? AND note IS NULL
                                  AND state IN ('duplicate','failed','unsupported','downloading')""", (key,))
        if not changed.rowcount:
            raise ValueError('Check inbox status. Captured notes require the ordinary review workflow')


def run(db, args):
    while True:
        results = drain(db, args.projector, args.capture_only)
        if results:
            print(json.dumps(results), flush=True)
        if not args.watch:
            return
        time.sleep(5)
