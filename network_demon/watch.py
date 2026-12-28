"""Poll local dates after each wake, including overdue work."""
import json
import time
from datetime import date

from . import store


def retire(db, key, state):
    if state not in ('dismissed', 'cancelled'):
        raise ValueError('Invalid reminder decision')
    with db:
        changed = db.execute("""UPDATE tasks SET state=? WHERE id=? AND kind='remind'
                                AND state='pending'""", (state, key))
        if not changed.rowcount:
            raise ValueError('No pending reminder')


def notices(db, today, days):
    for row in store.due(db, today):
        key = row['contact']
        if not store.contact(db, key)['blocked'] and not store.held(db, key):
            yield 'reminder', row
    for row in store.reconnect(db, days, today):
        if row['topics']:
            yield 'reconnect', row


def poll(db, today, days, emit):
    with db:
        db.execute('BEGIN IMMEDIATE')
        for kind, row in notices(db, today, days):
            inserted = db.execute("""INSERT INTO notices(kind,item,day) VALUES (?,?,?)
                                     ON CONFLICT DO NOTHING""", (kind, row['id'], today.isoformat()))
            if inserted.rowcount:
                emit(dict(row, kind=kind))


def run(db, days, once):
    while True:
        poll(db, date.today(), days, lambda item: print(json.dumps(item), flush=True))
        if once:
            return
        time.sleep(60)
