"""Private file exchange. No network listener or automatic profile changes."""
import base64
import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone

from . import image_input, lookup, store


def position_fields(entry):
    if entry.get('unbound'):
        return dict(unbound=True)
    if entry.get('unresolved'):
        return dict(unresolved=entry['claim'])
    if entry.get('target'):
        return dict(target=entry['target'])
    if entry.get('from_memory'):
        return dict(fromMemory=entry['from_memory'])
    return {'position': entry['position']} if entry.get('position') else {}


def snapshot(db, *, topics=()):
    people = []
    profiles = store.network_profiles(db)
    activity={}
    histories={}
    for receipt,label,first,last,days in db.execute("""SELECT receipt,label,first_day,last_day,days
            FROM chat_topic_history h JOIN chat_topics t ON t.id=h.topic"""):
        histories.setdefault(receipt,{})[label]=dict(first=first,last=last,days=days)
    for receipt,contact,summary in db.execute("""SELECT id,contact,json_extract(data,'$.activity') FROM contact_imports
            WHERE source='whatsapp' AND state='attached' AND json_extract(data,'$.activity') IS NOT NULL
            ORDER BY json_extract(data,'$.activity.last'),json_extract(data,'$.activity.days')"""):
        activity[contact]=dict(json.loads(summary),topics=histories.get(receipt,{}))
    suggested = {}
    if topics:
        from . import semantic
        for topic in dict.fromkeys(text.strip() for text in topics if text.strip()):
            if len(topic)>120 or re.search(r'\b(and|or|not|without|except|excluding|never)\b',topic,re.I):
                raise ValueError('Provide a single positive topic per line, up to 120 characters')
            for match in semantic.find(db,'Who can help with '+topic,semantic.similarity,profiles=profiles):
                for e in match['entries']:
                    if e.get('match')=='related':
                        key = (match['id'],e['kind'],e['value'])
                        suggested.setdefault(key,{})[topic.lower()] = e['similarity']
    from .friendships import LEVELS
    links={}
    for a,b,w,stamp in db.execute('SELECT * FROM active_friendships ORDER BY weight DESC,a,b'):
        for key,other in ((a,b),(b,a)):
            links.setdefault(key,[]).append(dict(kind='connection',target=other,value=profiles[other]['name'],
                weight=w,label=LEVELS[w-1],date=stamp[:10],ref='Confirmed by you'))
    for person in profiles.values():
        entries = [dict(kind=e['kind'], value=e['value'], date=e['created'][:10],
                        ref=lookup.citation(e), **position_fields(e)) for e in lookup.evidence(person)
                   if not e.get('from_memory') and not e.get('citation','').startswith(('chat:linkedin:','export:','meeting:')) and e['kind'] not in ('email', 'phone', 'website', 'contact_note', 'detail', 'memory', 'location', 'email_context', 'email_topic','followup')]
        entries.extend(links.get(person['id'],[]))
        for entry in entries:
            related = suggested.get((person['id'],entry['kind'],entry['value']))
            if related:
                entry['related'] = related
        for entry in entries:
            if entry['kind']=='exchange' and entry['value']=='WhatsApp' and person['id'] in activity:
                summary=activity[person['id']]
                if summary['last']==entry['date']:
                    entry['days']=summary['days']
                    entry['first']=summary['first']
                    for key in ('mutual','gap','resumed'):
                        if key in summary:
                            entry[key]=summary[key]
            if entry['kind']=='recurring' and 'import:whatsapp' in entry['ref']:
                stats=activity.get(person['id'],{}).get('topics',{}).get(entry['value'])
                if stats and stats['last']==entry['date']:
                    entry.update(first=stats['first'],days=stats['days'])
        people.append(dict(id=person['id'], name=person['name'], entries=entries,
                           restricted=bool(person['blocked'] or person['held'])))
    return dict(format='nd-profiles-1', created=datetime.now(timezone.utc).isoformat(), people=people)


def export(db, path, *, topics=()):
    data = json.dumps(snapshot(db,topics=topics)).encode()
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb') as file:
        file.write(data)


def decode(item):
    if not isinstance(item, dict) or set(item) != {'id','sent','kind','data'}:
        raise ValueError('Invalid mobile record')
    key, sent, kind, data = (item[k] for k in ('id','sent','kind','data'))
    if not isinstance(key, str) or not re.fullmatch(
            r'[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}', key):
        raise ValueError('Invalid capture ID')
    if type(sent) is not int or not 1 <= sent <= time.time()+86400 or not isinstance(data, str):
        raise ValueError('Check capture time and content')
    if kind == 'text' and data.strip() and len(data) <= 10000:
        return key, sent, kind, data, None
    if kind in ('voice','image'):
        raw = base64.b64decode(data, validate=True)
        valid = (image_input.supported(raw) if kind == 'image'
                 else raw.startswith((b'OggS', b'\x1aE\xdf\xa3', b'RIFF', b'ID3', b'\xff\xfb'))
                 or raw[4:8] == b'ftyp')
        if valid:
            return key, sent, kind, None, raw
    raise ValueError('Invalid or oversized mobile capture')


def receive(db, path):
    with path.open('rb') as file:
        batch = json.load(file)
    if (not isinstance(batch, dict) or batch.get('format') != 'nd-outbox-1'
            or not isinstance(batch.get('items'), list) or not 1 <= len(batch['items']) <= 500):
        raise ValueError('Expected a mobile outbox')
    media_bytes = sum(len(item['data']) for item in batch['items']
                      if isinstance(item,dict) and item.get('kind') in ('image','voice') and isinstance(item.get('data'),str))
    if path.stat().st_size - media_bytes > 32_000_000:
        raise ValueError('Import a smaller batch of text captures')
    added = 0
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("""CREATE TABLE IF NOT EXISTS mobile_receipts(
            uuid TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, inbox INTEGER UNIQUE REFERENCES tg_inbox)""")
        for item in batch['items']:
            key, sent, kind, body, payload = decode(item)
            fingerprint = hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
            old = db.execute('SELECT fingerprint FROM mobile_receipts WHERE uuid=?', (key,)).fetchone()
            if old:
                if old[0] != fingerprint:
                    raise ValueError('Conflicting mobile capture ID')
                continue
            digest = hashlib.sha256(payload).hexdigest() if payload else None
            row = db.execute("""INSERT INTO tg_inbox(bot,kind,sent,body,payload,digest,state)
                                VALUES (0,?,?,?,?,?,'queued')""", (kind,sent,body,payload,digest))
            db.execute('INSERT INTO mobile_receipts VALUES (?,?,?)', (key,fingerprint,row.lastrowid))
            added += 1
    return dict(queued=added, repeated=len(batch['items'])-added)


def gaps(snapshot):
    """Describe evidence coverage without inferring current employment."""
    fields = {'Employer': ('employer', 'affiliation', 'former'),
              'Role': ('role',), 'Expertise': ('specialism',)}
    rows = []
    for person in snapshot['people']:
        row = {'name': person['name']}
        for label, kinds in fields.items():
            matches = [e for e in person['entries'] if e['kind'] in kinds]
            if not matches:
                status = 'missing'
            elif len({e['value'].casefold() for e in matches}) > 1:
                status = 'multiple values'
            elif all('import:' in e['ref'] and 'whatsapp' not in e['ref'] for e in matches):
                status = 'undated'
            else:
                status = 'dated evidence'
            row[label] = status
        rows.append(row)
    return rows
