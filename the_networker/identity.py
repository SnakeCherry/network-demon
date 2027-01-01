"""Explicit identity decisions and append-only profile amendments."""
from difflib import SequenceMatcher


def suggestions(db, name):
    if not name:
        return []
    text = name.casefold()
    results = []
    for row in db.execute('SELECT * FROM active_contacts'):
        other = row['name'].casefold()
        if text == other:
            reason = 'exact name'
        elif set(text.split()) <= set(other.split()) or set(other.split()) <= set(text.split()):
            reason = 'partial name'
        elif len(text) >= 4 and SequenceMatcher(None, text, other).ratio() >= .8:
            reason = 'similar spelling'
        else:
            continue
        last = db.execute("""SELECT created, body FROM notes JOIN reviews ON note=id
                             WHERE contact=? AND state='accepted' ORDER BY id DESC LIMIT 1""",
                          (row['id'],)).fetchone()
        results.append(dict(row, reason=reason, last=dict(last) if last else None))
    return results


def duplicates(db):
    for row in db.execute('SELECT id,name FROM active_contacts'):
        for match in suggestions(db, row['name']):
            if match['id'] > row['id']:
                yield dict(contact=dict(row), possible_duplicate=match)


def invalidate(db, ids):
    db.execute("""UPDATE previews SET state='invalidated' WHERE state='ready' AND task IN
                  (SELECT tasks.id FROM tasks JOIN notes ON tasks.note=notes.id
                   WHERE contact IN (?,?))""", ids)
    db.execute("""UPDATE tasks SET state='paused' WHERE kind='draft' AND state='pending'
                  AND note IN (SELECT id FROM notes WHERE contact IN (?,?))""", ids)


def merge(db, keep, duplicate, *, expected=None):
    from . import store
    if keep == duplicate:
        raise ValueError('Choose two different contacts')
    with db:
        db.execute('BEGIN IMMEDIATE')
        a, b = store.contact(db, keep), store.contact(db, duplicate)
        from . import contact_icons
        if expected is not None:
            if tuple(contact_icons.checked(db,p) for p in expected)!=(keep,duplicate):
                raise ValueError("Check the selected contacts.")
        icon=contact_icons.current(db,keep) or contact_icons.current(db,duplicate)
        if icon:
            db.execute("INSERT OR REPLACE INTO contact_icons VALUES (?,?)",(keep,icon))
        db.execute("DELETE FROM contact_icons WHERE contact=?",(duplicate,))
        if db.execute("""SELECT 1 FROM notes LEFT JOIN reviews ON reviews.note=notes.id
                         WHERE contact IN (?,?) AND (state IS NULL OR state IN ('pending','rejected'))""",
                      (keep, duplicate)).fetchone():
            raise ValueError('Resolve pending notes for both contacts first')
        invalidate(db, (keep, duplicate))
        from . import friendships
        friendships.merge(db,keep,duplicate)
        db.execute("UPDATE claim_targets SET target=? WHERE target=?",(keep,duplicate))
        db.execute('UPDATE shared_events SET version=version+1 WHERE id IN (SELECT event FROM event_members WHERE contact=?)',(duplicate,))
        db.execute('UPDATE OR IGNORE video_sightings SET contact=? WHERE contact=?',(keep,duplicate))
        db.execute('DELETE FROM video_sightings WHERE contact=?',(duplicate,))
        db.execute('UPDATE OR IGNORE face_samples SET contact=? WHERE contact=?',(keep,duplicate))
        db.execute('DELETE FROM face_samples WHERE contact=?',(duplicate,))
        db.execute('UPDATE OR IGNORE event_members SET contact=? WHERE contact=?',(keep,duplicate))
        db.execute('DELETE FROM event_members WHERE contact=?',(duplicate,))
        db.execute('INSERT INTO merges(old,kept) VALUES (?,?)', (duplicate, keep))
        db.execute('UPDATE notes SET contact=? WHERE contact=?', (keep, duplicate))
        db.execute('UPDATE contact_imports SET contact=? WHERE contact=?', (keep, duplicate))
        db.execute('UPDATE images SET contact=? WHERE contact=?', (keep, duplicate))
        db.execute("UPDATE claims SET state='stale' WHERE state='pending' AND contact IN (?,?)",
                   (keep, duplicate))
        db.execute("UPDATE OR IGNORE claims SET contact=? WHERE contact=? AND state='accepted'",
                   (keep,duplicate))
        db.execute("UPDATE claims SET state='stale' WHERE contact=? AND state='accepted'", (duplicate,))
        if a['blocked'] or b['blocked']:
            store._block(db, keep)


def apply_change(event, change):
    kind, old, new = (change[field] for field in ('kind', 'old', 'new'))
    facts = event['facts']
    if kind=='introduction' and (facts.get(kind) or {}).get('name')==old:
        if new:
            facts[kind]['name']=new
        else:
            del facts[kind]
        return
    if kind == 'education':
        matches = [p for p in event['periods'] if p['kind'] == kind and p['value'] == old]
        if not matches:
            raise ValueError('Check the school name on this note')
        for entry in matches:
            if new:
                entry.update(value=new, corrected=True)
            else:
                event['periods'].remove(entry)
        return
    if kind in ('employer', 'former', 'interest'):
        if facts.get(kind) != old:
            raise ValueError('Check the current value on this note')
        if new:
            facts[kind] = new
        else:
            del facts[kind]
        if kind != 'interest':
            event['periods'] = [p for p in event['periods'] if p['kind'] != kind]
            return
        kind = 'likes'
    elif kind == 'likes' and 'interest' in facts:
        facts.pop('interest')
    items = event['observations']
    matches = [i for i in items if i['kind'] == kind and i['value'] == old]
    if not matches and change['kind'] != 'interest':
        raise ValueError('Check the observation and current value')
    for item in matches:
        if new:
            item.update(value=new, corrected=True)
        else:
            items.remove(item)


def correct(db, note, kind, old, new):
    from . import store
    if not old.strip() or old == new or (new is not None and not new.strip()):
        raise ValueError('Provide a distinct correction or remove the fact')
    with db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("""SELECT contact FROM notes JOIN reviews ON note=id
                            WHERE id=? AND state='accepted'""", (note,)).fetchone()
        if not row:
            raise ValueError('Choose an accepted note')
        key = row['contact']
        event = next(e for e in store.profile(db, key)['history'] if e['id'] == note)
        apply_change(event, dict(kind=kind, old=old, new=new))
        db.execute('INSERT INTO corrections(note,kind,old,new) VALUES (?,?,?,?)',
                   (note, kind, old, new))
        invalidate(db, (key, key))


def edit_contact(db,action,key,expected,new_name=None):
    """Trash keeps receipts and stable IDs for replay, restoration and friendships."""
    from . import store
    if type(key)!=int or action not in ('rename-contact','delete-contact','restore-contact'):
        raise ValueError('Choose a contact and action.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if action=='restore-contact':
            row=db.execute('SELECT name FROM contacts JOIN deleted_contacts ON contact=id WHERE id=?',(key,)).fetchone()
        else:
            row=store.contact(db,key)
        if not row or row['name']!=expected:
            raise ValueError('Contact changed. Refresh and check the name.')
        if action=='restore-contact':
            db.execute('DELETE FROM deleted_contacts WHERE contact=?',(key,))
        elif action=='delete-contact':
            invalidate(db,(key,key))
            db.execute('INSERT INTO deleted_contacts(contact) VALUES (?)',(key,))
        else:
            if not isinstance(new_name,str) or not new_name.isprintable() or not 1<=len(new_name.strip())<=160:
                raise ValueError('Enter a name of up to 160 characters.')
            new_name=new_name.strip()
            if new_name!=expected:
                invalidate(db,(key,key))
                db.execute('UPDATE contacts SET name=? WHERE id=?',(new_name,key))
        return dict(id=key)
