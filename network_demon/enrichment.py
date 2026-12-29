"""Field-level evidence. Source text never enters the intent interpreter."""
import http.client
import json
import re
from urllib.parse import urlencode

from . import store, identity

LABELS = {'company':'affiliation', 'employer':'affiliation', 'role':'role', 'title':'role',
          'specialism':'specialism', 'expertise':'specialism', 'education':'education',
          'project':'work', 'website':'website'}
PROPERTIES = {'P108':'affiliation', 'P69':'education', 'P106':'role', 'P101':'specialism', 'P800':'work'}


def suggest(db, lines):
    """Require two separate lines and one unambiguous name/employer pair."""
    terms = {line.strip().casefold() for line in lines}
    named = [row for row in db.execute('SELECT id,name FROM active_contacts')
             if row['name'].casefold() in terms]
    if len({row['name'].casefold() for row in named}) != 1:
        return None
    matches = []
    for row in named:
        history = store.profile(db, row['id'])['history']
        employers = {note['facts'][k].casefold() for note in history
                     for k in ('employer','former') if note['facts'].get(k)}
        if (employers & terms) - {row['name'].casefold()}:
            matches.append(row['id'])
    return matches[0] if len(matches) == 1 else None


def card_fields(data):
    for line in data['text'].splitlines():
        line = line.strip()
        for key, kind in [('emails','email'), ('phones','phone')]:
            for value in data.get(key, []):
                if value in line:
                    yield kind, value, line
        label, _, value = line.partition(':')
        kind = LABELS.get(label.strip().casefold())
        if kind and value.strip():
            yield kind, value.strip(), line


def revision(db, key):
    # A later acceptance, correction or merge changes the evidence available for review.
    return json.dumps(list(db.execute("""SELECT
        (SELECT count(*) FROM notes JOIN reviews ON note=id WHERE contact=? AND state='accepted'),
        (SELECT max(c.id) FROM corrections c JOIN notes n ON c.note=n.id WHERE n.contact=?),
        (SELECT count(*) FROM merges WHERE kept=? OR old=?)""", (key,key,key,key)).fetchone()))


def propose(db, key, source, fields):
    stamp = revision(db, key)
    for kind, value, quote in fields:
        if kind not in set(LABELS.values()) | {'email','phone'} or not value or len(value)>240:
            continue
        db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp) VALUES (?,?,?,?,?,?)
                      ON CONFLICT(contact,kind,value,source) DO UPDATE SET stamp=excluded.stamp,
                      state='pending' WHERE claims.state='stale'""",
                   (key,kind,value,quote,source,stamp))


def from_image(db, image):
    with db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT * FROM images WHERE id=? AND state='accepted'", (image,)).fetchone()
        if not row:
            raise ValueError('Verify and attach the image to a contact first')
        data = json.loads(row['data'])
        propose(db, row['contact'], 'image:'+data['sha256'], card_fields(data))


def conflicts(db, row):
    kinds = ('employer','former') if row['kind']=='affiliation' else (row['kind'],)
    from .lookup import evidence
    entries = evidence(store.profile(db, row['contact']))
    return sorted({e['value'] for e in entries if e['kind'] in kinds + (row['kind'],)
                   and e['value'].casefold() != row['value'].casefold()})


def review(db, key, action, *, contact, confirm=False, related=()):
    with db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT * FROM claims WHERE id=? AND contact=?", (key,contact)).fetchone()
        if not row:
            raise ValueError('Check claim ID and contact')
        if action=='revoke' and row['state']=='accepted':
            state = 'revoked'
            if row['source'].startswith('workcheck:'):
                db.execute("UPDATE claims SET state='revoked',decided=CURRENT_TIMESTAMP WHERE contact=? AND source=? AND state='accepted'",
                           (contact,row['source']))
        elif action in ('accept','reject') and row['state']=='pending':
            state = 'accepted' if action=='accept' else 'rejected'
            if action=='accept':
                store.contact(db, contact)
                if row['stamp'] != revision(db,contact):
                    db.execute("UPDATE claims SET state='stale' WHERE id=?", (key,))
                    return 'stale'
                if conflicts(db,row) and not confirm:
                    raise ValueError('Review differing values in claims, then use --confirm-difference')
        else:
            raise ValueError('Claim is no longer available for that decision')
        db.execute("UPDATE claims SET state=?, decided=CURRENT_TIMESTAMP WHERE id=?", (state,key))
        for other in related:
            changed = db.execute('''UPDATE claims SET state=?,decided=CURRENT_TIMESTAMP
                WHERE id=? AND contact=? AND state='pending' AND kind=? AND value=? AND stamp=?
                AND (source LIKE 'import:%' OR source LIKE 'image:%') ''',(state,other,contact,row['kind'],row['value'],row['stamp']))
            if not changed.rowcount:
                raise ValueError('The evidence changed. Reload before deciding.')
        if state in ('accepted','revoked'):
            identity.invalidate(db,(contact,contact))
        return state


def entities(ids, props):
    params = urlencode(dict(action='wbgetentities', ids='|'.join(ids), props=props,
                            languages='en', format='json'))
    conn = http.client.HTTPSConnection('www.wikidata.org', timeout=20)
    try:
        conn.request('GET','/w/api.php?'+params, headers={
            'User-Agent':'Network-Demon/0.8 (https://github.com/SnakeCherry/network-demon)'})
        response = conn.getresponse()
        raw = response.read(4_000_001)
        if response.status != 200 or len(raw)>4_000_000:
            raise ValueError('Could not read Wikidata response')
        return json.loads(raw)['entities']
    finally:
        conn.close()


def wikidata(db, key, qid):
    """Only contact the fixed public API for an explicitly supplied public identity."""
    if not re.fullmatch(r'Q[1-9][0-9]{0,16}', qid):
        raise ValueError('Provide a Wikidata Q ID')
    person = store.contact(db,key)
    stamp = revision(db,key)
    entity = entities([qid], 'info|labels|claims')[qid]
    if entity['labels']['en']['value'].casefold() != person['name'].casefold():
        raise ValueError('Public name does not match the selected contact')
    def values(prop):
        for entry in entity['claims'].get(prop, []):
            snak = entry['mainsnak']
            value = snak.get('datavalue',{}).get('value',{})
            if entry['rank'] != 'deprecated' and isinstance(value,dict):
                identifier = value.get('id','')
                if re.fullmatch(r'Q[1-9][0-9]*', identifier):
                    yield identifier
    if 'Q5' not in values('P31'):
        raise ValueError('Expected a person')
    pairs = [(prop, identifier) for prop in PROPERTIES for identifier in values(prop)][:40]
    labels = entities(sorted({item for _,item in pairs}), 'labels') if pairs else {}
    fields = []
    for prop, identifier in pairs:
        label = labels.get(identifier,{}).get('labels',{}).get('en',{}).get('value')
        if label:
            fields.append((PROPERTIES[prop], label, f'{qid} {prop} {identifier} · {label}'))
    with db:
        db.execute('BEGIN IMMEDIATE')
        store.contact(db,key)
        if revision(db,key) != stamp:
            raise ValueError('Profile changed during lookup')
        propose(db,key,f"https://www.wikidata.org/wiki/{qid}?oldid={int(entity['lastrevid'])}",fields)
