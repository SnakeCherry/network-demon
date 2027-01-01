"""Local display portraits. These do not enrol contacts for face matching."""
import base64
import hashlib
from . import store


def current(db,key):
    row=db.execute("""SELECT digest FROM contact_icons WHERE contact=? UNION ALL
        SELECT l.digest FROM import_photo_links l JOIN contact_imports i ON i.id=l.receipt
        WHERE i.contact=? AND i.state='attached' LIMIT 1""",(key,key)).fetchone()
    return row[0] if row else None


def put(db,key,jpeg):
    if not isinstance(jpeg,str) or len(jpeg)>60000:
        raise ValueError('Choose a smaller photo.')
    payload=base64.b64decode(jpeg,validate=True)
    if not payload.startswith(b'\xff\xd8\xff') or not payload.endswith(b'\xff\xd9'):
        raise ValueError('Choose a JPEG photo.')
    digest=hashlib.sha256(payload).hexdigest()
    db.execute('INSERT OR IGNORE INTO import_photos VALUES (?,?)',(digest,payload))
    db.execute('INSERT OR REPLACE INTO contact_icons VALUES (?,?)',(key,digest))


def checked(db,person):
    if not isinstance(person,dict) or type(person.get('id'))!=int:
        raise ValueError('Select a saved contact.')
    key=person['id']
    if store.contact(db,key)['name']!=person.get('name') or current(db,key)!=person.get('avatar'):
        raise ValueError('This profile changed. Refresh and try again.')
    return key


def upload(db,item):
    with db:
        db.execute('BEGIN IMMEDIATE')
        key=checked(db,item.get('person'))
        put(db,key,item.get('jpeg'))
    return dict(id=key)
