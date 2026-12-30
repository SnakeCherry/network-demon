"""Review-only evidence, isolated from note interpretation."""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from . import image_input, store, enrichment


def read_image(path):
    raw = path.read_bytes()
    command = (['swift', str(Path(__file__).with_name('read_image.swift'))]
               if sys.platform == 'darwin' else ['tesseract', 'stdin', 'stdout'])
    result = subprocess.run(command, input=image_input.readable(raw), stdout=subprocess.PIPE, check=True, timeout=90)
    return result.stdout.decode(), hashlib.sha256(raw).hexdigest()


def stage(db, path, *, note=None, reading=None, inbox=None):
    text, digest, description = reading if reading else (*read_image(path), '')
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines and not description.strip():
        raise ValueError('No text detected')
    name = next((line for line in lines if all(w.isalpha() for w in line.split())
                 and len(line.split()) <= 4), None)
    # A screenshot can start with a window title and mention several people.
    if note is not None:
        transcript = db.execute('SELECT body FROM notes WHERE id=?', (note,)).fetchone()[0]
        anchors = [line for line in lines if len(line.split()) in (2, 3, 4)
                   and all(w.isalpha() for w in line.split())
                   and db.execute('SELECT mentions(?,?)', (transcript, line)).fetchone()[0]]
        if len(anchors) == 1:
            name = anchors[0]
    known = {row["name"].casefold() for row in db.execute("SELECT name FROM active_contacts")}
    names = list(dict.fromkeys(line for line in lines if line.casefold() in known))
    if names:
        name = names[0] if len(names) == 1 else None
    details = dict(path=str(path.resolve()), sha256=digest, text=text, suggested_name=name,
                   emails=re.findall(r'[\w.+-]+@[\w.-]+\.\w+', text),
                   phones=re.findall(r'\+?\d[\d ().-]{6,}\d', text))
    if note is not None:
        details.update(source_note=note, description=description,
                       reader='Qwen3.5-9B' if reading else 'OCR')
    matches = sorted({key for candidate in names or ([name] if name else [])
                      for key in store.candidates(db, candidate)})
    if inbox is not None:
        details.update(path=f'inbox/{inbox}', inbox=inbox, description=description,
                       reader='Qwen3.5-9B' if reading else 'OCR')
    details["suggested_contact"] = enrichment.suggest(db, lines)
    with db:
        key = db.execute('INSERT INTO images(data) VALUES (?)', (json.dumps(details),)).lastrowid
        if inbox is not None:
            changed = db.execute("""UPDATE tg_inbox SET image=?,state='review',error=NULL
                                  WHERE id=? AND state='queued' AND image IS NULL""", (key,inbox))
            if not changed.rowcount:
                raise ValueError("Inbox image already extracted or unavailable")
    return dict(details, image=key, candidates=matches, ambiguous=len(matches) != 1)


def review(db, key, target, name):
    with db:
        row = db.execute("""UPDATE images SET state=? WHERE id=? AND state='pending'
                            RETURNING data""", ('accepted' if target else 'rejected', key)).fetchone()
        if not row:
            raise ValueError('No pending image')
        if target:
            person = store.contact(db, target)
            lines = json.loads(row[0])['text'].splitlines()
            if not name or name != person['name'] or name.casefold() not in {
                    line.strip().casefold() for line in lines}:
                raise ValueError('Verify contact ID and exact name against an image line')
            db.execute('UPDATE images SET contact=? WHERE id=?', (target, key))
            data = json.loads(row[0])
            enrichment.propose(db,target,'image:'+data['sha256'],enrichment.card_fields(data))
