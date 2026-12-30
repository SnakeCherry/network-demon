"""Immutable local previews. No transport or provider credentials."""
import json
import re
from datetime import datetime

from . import store


def source(db, task):
    row = db.execute("""SELECT t.id AS task,n.id AS note,n.contact,c.name,n.body,
        (SELECT max(id) FROM notes) AS revision FROM tasks t
        JOIN notes n ON t.note=n.id JOIN active_contacts c ON n.contact=c.id
        JOIN reviews r ON r.note=n.id WHERE t.id=? AND t.kind='draft'
        AND t.state='pending' AND r.state='accepted' AND NOT c.blocked""", (task,)).fetchone()
    if not row or store.held(db, row["contact"]):
        raise ValueError("Need an eligible accepted draft")
    return dict(row)


def prepare(db, task, channel, recipient, text, start=None, end=None, location=None):
    if channel not in ('gmail', 'calendar', 'linkedin') or not text.strip() or not recipient.strip():
        raise ValueError("Channel, recipient and text required")
    if channel != 'linkedin' and not re.fullmatch(r'[^\s@,;<>]+@[^\s@,;<>]+', recipient):
        raise ValueError("Specify one email address")
    if channel == 'calendar':
        a, b = (datetime.fromisoformat(t or '') for t in (start, end))
        if not a.tzinfo or not b.tzinfo or a >= b:
            raise ValueError("Use increasing timestamps with UTC offsets")
    elif any(x is not None for x in (start, end, location)):
        raise ValueError("Event fields require calendar")
    with db:
        db.execute("BEGIN IMMEDIATE")
        data = dict(source(db, task), channel=channel, recipient=recipient, text=text,
                    start=start, end=end, location=location)
        db.execute("UPDATE previews SET state='replaced' WHERE task=? AND state='ready'", (task,))
        key = db.execute("INSERT INTO previews(task,payload) VALUES (?,?)",
                         (task, json.dumps(data))).lastrowid
        return dict(data, preview=key, mode='manual' if channel == 'linkedin' else 'simulation')


def decide(db, key, decision):
    with db:
        row = db.execute("""UPDATE previews SET state=? WHERE id=? AND state='ready'
                            RETURNING payload""", (decision, key)).fetchone()
        if not row:
            raise ValueError("Preview missing or already used")
        data = json.loads(row[0])
        task = data['task']
        if decision in ('reply', 'cancel'):
            store_state = 'cancelled'
        else:
            if decision not in ('simulate', 'uncertain') or data['channel'] == 'linkedin':
                raise ValueError("LinkedIn is manual only. Choose a simulation for other channels")
            if not source(db, task).items() <= data.items():
                raise ValueError("Ledger changed. Prepare again")
            store_state = 'simulated' if decision == 'simulate' else 'simulation_unknown'
        db.execute("""UPDATE tasks SET state=? WHERE id=? AND state IN ('pending','paused')""",
                   (store_state, task))
        return dict(preview=key, result=decision, sent=False)
