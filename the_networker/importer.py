"""Local, replay-safe address book import. One transaction per invocation."""
import hashlib
from difflib import SequenceMatcher
import json
import re
from collections import Counter, defaultdict

from . import chat_identity, contact_files, contact_rules, enrichment, graph, identity, lookup, store


def tokens(name, facts):
    yield 'name', graph.normal(name)
    parts = graph.normal(name).split()
    if len(parts) >= 2:
        yield 'short_name', (parts[0], parts[-1])
    for kind, raw in facts:
        value = contact_files.normalize(kind, raw)
        if kind == 'email' and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', value):
            yield kind, value
        elif kind == 'phone' and re.fullmatch(r'\+[1-9]\d{7,14}', value):
            yield kind, value
        elif kind == 'phone' and re.fullmatch(r'\d{7,15}', value):
            yield 'local_phone', value
        elif kind == 'website' and re.fullmatch(r'https?://(?:www\.)?linkedin\.com/in/[^/?#]+/?',value,re.I):
            yield 'linkedin', value.rstrip('/').split('/')[-1].casefold()


STRONG = {'email', 'phone', 'linkedin'}


class Index:
    def __init__(self, db):
        self.names = {}
        self.pending_names = defaultdict(set)
        for row in db.execute("SELECT data FROM contact_imports WHERE state='pending' AND source!='whatsapp'"):
            item = json.loads(row['data'])
            for token in tokens(item['name'],item['facts']):
                if token[0] in STRONG:
                    self.pending_names[token].add(graph.normal(item['name']))
        self.by_key = defaultdict(set)
        self.keys = defaultdict(set)
        self.facts = defaultdict(lambda: defaultdict(set))
        for key, person in store.network_profiles(db).items():
            facts = [(e['kind'], e['value']) for e in lookup.evidence(person)
                     if not e.get('position',{}).get('inferred') and e['kind'] in ('email','website','phone','role','employer','former','affiliation','connected_on')]
            self.add(key, person['name'], facts)

    def add(self, key, name, facts):
        self.names[key] = name
        for token in tokens(name, facts):
            self.by_key[token].add(key)
            self.keys[key].add(token)
        for kind,value in facts:
            if kind in ('employer','former'):
                kind = 'affiliation'
            self.facts[key][kind].add(graph.normal(contact_files.normalize(kind,value)))

    def score(self, item, key):
        shared = {k for k,v in set(tokens(item['name'],item['facts'])) & self.keys[key]}
        reasons = sorted(shared)
        points = 65 if shared & STRONG else 35 if 'local_phone' in shared else 0
        if 'name' in shared:
            points += 30
        elif 'short_name' in shared:
            points += 20
        elif SequenceMatcher(None,graph.normal(item['name']),graph.normal(self.names[key])).ratio() >= .8:
            points += 10
            reasons.append('similar spelling')
        if len(shared & STRONG)>1:
            points += 5
        for kind,value in item['facts']:
            if kind in ('phone','email') and self.facts[key][kind] and graph.normal(value) not in self.facts[key][kind]:
                reasons.append('different '+kind)
                points -= 20
        return dict(score=max(0,points), signals=reasons)

    def candidates(self, item):
        keys = set(tokens(item['name'],item['facts']))
        matches = set().union(*(self.by_key[k] for k in keys))
        if item.get('unnamed'):
            return 'unnamed',sorted(matches)
        if not matches:
            return 'create', []
        if len(matches)==1:
            key = next(iter(matches))
            shared = {k for k,v in keys & self.keys[key]}
            if 'name' in shared and shared & STRONG and len(item['name'].split()) >= 2:
                for kind,value in item['facts']:
                    known = self.facts[key][kind]
                    if known and graph.normal(value) not in known:
                        return 'conflict', [key]
                if automatic_target(self, 'directory', item) == key:
                    return 'match', [key]
        return 'ambiguous', sorted(matches,key=lambda k:(-self.score(item,k)['score'],k))


def automatic_target(index, source, item):
    """Use accepted identifiers or corroborated chat labels, never fuzzy scores."""
    if source=='linkedin-messages':
        from .linkedin_messages import target
        return target(index,item)
    if item.get('unnamed'):
        return None
    name = graph.normal(item['name'])
    keys = set(tokens(name, item['facts']))
    candidates = set().union(*(index.by_key[t] for t in keys))
    if len(candidates) != 1:
        return None
    key = candidates.pop()
    target = graph.normal(index.names[key])
    shared = {kind for kind, _ in keys & index.keys[key]}
    for token in keys:
        if token[0] in STRONG and index.pending_names.get(token,set()) - {name,target}:
            return None
    if source == 'whatsapp':
        if not item.get('activity') or not chat_identity.supports(index, item, key):
            return None
        if chat_identity.phone(item):
            return key if 'phone' in shared else None
        # A saved full label plus an independently observed direct greeting or
        # introduction. A first-name clue must itself identify just one person.
        if name != target or not re.fullmatch(r"[^\W\d_]{2,}(?:[ '-][^\W\d_]{2,})+", name) or ' ' not in name:
            return None
        for kind, clue, *_ in item.get('chat_clues', []):
            if kind not in ('self_name', 'addressed_name'):
                continue
            if clue == name or (clue == name.split()[0] and
                    sum(graph.normal(n).split()[:1] == [clue] for n in index.names.values()) == 1):
                return key
        return None
    if not shared & STRONG or not (name == target or 'short_name' in shared):
        return None
    for kind, value in item['facts']:
        known = index.facts[key].get(kind)
        if known and graph.normal(contact_files.normalize(kind,value)) not in known:
            return None
    return key


def reconcile(db):
    """Revisit pending imports inside the caller's write transaction."""
    index = Index(db)
    linked = []
    rows = db.execute("""SELECT * FROM contact_imports WHERE state='pending'
                         ORDER BY source='whatsapp',id""").fetchall()
    for row in rows:
        item = json.loads(row['data'])
        target = automatic_target(index, row['source'], item)
        if target is not None:
            attach(db, index, row, item, target)
            linked.append((row['id'], target))
    return linked


def propose_notes(db, key, source, notes):
    stamp = enrichment.revision(db,key)
    for kind,value,quote in contact_rules.proposed(notes):
        db.execute("""INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp)
                      VALUES (?,?,?,?,?,?)""",(key,kind,value,quote,source+':note',stamp))


def attach(db, index, row, item, key):
    if key is None:
        key = db.execute('INSERT INTO contacts(name) VALUES (?)',(item['name'],)).lastrowid
    else:
        store.contact(db,key)
        identity.invalidate(db,(key,key))
    source = 'import:'+row['source']
    accepted = []
    stamp = enrichment.revision(db,key)
    for kind,value in item['facts']:
        known = index.facts[key][kind]
        pending = bool(known and graph.normal(value) not in known)
        state = 'pending' if pending else 'accepted'
        inserted = db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,decided)
              VALUES (?,?,?,?,?,?,?,CASE WHEN ?='accepted' THEN CURRENT_TIMESTAMP END)
              ON CONFLICT(contact,kind,value,source) DO NOTHING""",
              (key,kind,value,f"{kind} · {value}",source,stamp,state,state))
        if inserted.rowcount and not pending:
            accepted.append((kind,value))
    for institution in item.get('education',[]):
        db.execute('''INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp,state,decided)
                      VALUES (?,'education',?,?,?,?,'accepted',CURRENT_TIMESTAMP)''',
                   (key,institution,' · '.join([item['original_name']]+item.get('education_labels',[])),source+':tag',stamp))
    if row['source']=='linkedin-messages':
        from .linkedin_messages import record
        record(db,key,item)
    if row['source']=='whatsapp':
        from . import whatsapp
        whatsapp.apply_facts(db,key,{(k,v):(d,n,state) for k,v,d,n,state in item['observations']},Counter())
    if row['source']=='sent-mail':
        from . import sent_mail
        sent_mail.record(db,key,item['mail'].values())
    propose_notes(db,key,source,item.get('notes',[]))
    index.add(key, store.contact(db,key)['name'],accepted)
    db.execute("UPDATE contact_imports SET state='attached',contact=? WHERE id=?", (key,row['id']))
    return key


def run(db, files, apply=False, details=False, rules=None):
    rules = rules or {}
    if not files:
        raise ValueError('Provide --linkedin, --apple, --google or --samsung with an export path')
    counts = Counter()
    issues, seen = [], Counter()
    with db:
        db.execute('BEGIN IMMEDIATE')
        index = Index(db)
        for source,path in files:
            for line,item,error in contact_files.read(source,path):
                counts['rows'] += 1
                info = dict(source=source,line=line)
                if error:
                    counts['invalid'] += 1
                    issues.append(dict(info,error=error))
                    continue
                photos = item.pop('photos',[])
                # Preserve Batch 10 receipt keys even when local rules change.
                core = {k:item[k] for k in ('name','facts')}
                digest = hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()
                # Identical name-only rows might be different people. Preserve multiplicity
                # within a file while making a replay of the same file idempotent.
                occurrence = 0
                if not any(k in STRONG for k,_ in tokens(item['name'],item['facts'])):
                    seen[source,path,digest] += 1
                    occurrence = seen[source,path,digest]
                contact_rules.prepare(item,rules)
                if 'education' in item:
                    counts['tagged'] += 1
                if 'original_phones' in item:
                    counts['normalised_numbers'] += len(item['original_phones'])
                counts['notes'] += len(item.get('notes',[]))
                counts['photos'] += len(photos)
                data = json.dumps(item,sort_keys=True)
                inserted = db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data)
                    VALUES (?,?,?,?) ON CONFLICT(source,digest,occurrence) DO NOTHING""",
                    (source,digest,occurrence,data))
                if inserted.rowcount:
                    receipt = inserted.lastrowid
                else:
                    old = db.execute('''SELECT id,data,contact FROM contact_imports
                        WHERE source=? AND digest=? AND occurrence=?''',(source,digest,occurrence)).fetchone()
                    receipt = old['id']
                    previous = json.loads(old['data'])
                    new_notes = [n for n in item.get('notes',[]) if n not in previous.get('notes',[])]
                    if new_notes:
                        if old['contact']:
                            propose_notes(db,old['contact'],'import:'+source,new_notes)
                        previous.setdefault('notes',[]).extend(new_notes)
                        db.execute('UPDATE contact_imports SET data=? WHERE id=?',(json.dumps(previous,sort_keys=True),receipt))
                for photo in photos:
                    fingerprint = hashlib.sha256(photo).hexdigest()
                    db.execute('INSERT OR IGNORE INTO import_photos VALUES (?,?)',(fingerprint,photo))
                    db.execute('INSERT OR IGNORE INTO import_photo_links VALUES (?,?)',(receipt,fingerprint))
                if not inserted.rowcount:
                    counts['repeated'] += 1
                    continue
                row = dict(id=receipt,source=source)
                action,candidates = index.candidates(item)
                counts[action] += 1
                if details:
                    issues.append(dict(info,**item,action=action,candidates=candidates))
                if action in ('create','match'):
                    attach(db,index,row,item,candidates[0] if candidates else None)
        if not counts['rows']:
            raise ValueError('No contact rows')
        linked = reconcile(db)
        if linked:
            counts['reconciled'] = len(linked)
        result = graph.build(db)
        companies = Counter()
        pairs = {(e['source'],e['target']) for e in result['edges'] if e['kind'] in ('employer','former','affiliation')}
        companies.update(org for _,org in pairs)
        report = dict(applied=apply, counts=dict(+counts), details=issues,
                      people=len(index.keys), companies=len(companies),
                      shared_companies=sum(n>1 for n in companies.values()),
                      awaiting_review=db.execute("SELECT count(*) FROM contact_imports WHERE state='pending'").fetchone()[0])
        if not apply:
            db.rollback()
        return report


def pending(db):
    index = Index(db)
    for row in db.execute("SELECT * FROM contact_imports WHERE state='pending' ORDER BY id"):
        item = json.loads(row['data'])
        item.pop('mail',None)
        item.pop('recap',None)
        item.pop('anchors',None)
        item.pop('proposals',None)
        item.pop('deep_facts',None)
        reason, ids = index.candidates(item)
        if row['source']=='sent-mail':
            ids=list(dict.fromkeys(ids+[k for k in item.pop('possible',[]) if k in index.names]))
        if row['source']=='whatsapp':
            extra,item['suggested']=chat_identity.suggest(index,item)
            ids=list(dict.fromkeys([*ids,*extra]))
            item['context_conflict']=chat_identity.conflict(item) or any(
                not chat_identity.supports(index,item,key) for key in ids if key not in extra)
            if item['context_conflict']:
                ids=[]
                item['suggested']=None
            item['unmatched_phone']=bool(chat_identity.phone(item) and not ids)
            if item.get('chat_clues') and ids:
                reason='context'
        yield dict(id=row['id'],source=row['source'],**item,reason=reason,
                   candidates=[dict(id=k,name=store.contact(db,k)['name'],**index.score(item,k),
                                    fields={f:sorted(v) for f,v in index.facts[k].items() if v}) for k in ids])


def resolve(db, key, target=None, skip=False, *, profile=None):
    with db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT * FROM contact_imports WHERE id=? AND state='pending'",(key,)).fetchone()
        if not row:
            raise ValueError('Choose a pending import ID')
        if skip:
            db.execute("UPDATE contact_imports SET state='skipped' WHERE id=?", (key,))
            return dict(skipped=key)
        item = json.loads(row['data'])
        note=''
        if profile is not None:
            if target is not None or not isinstance(profile,dict):
                raise ValueError('Check the new profile.')
            name=profile.get('name')
            note=profile.get('note','')
            if not isinstance(name,str) or not 1<=len(name.strip())<=160 or not name.isprintable():
                raise ValueError('Enter a name up to 160 characters.')
            if not isinstance(note,str) or len(note)>500:
                raise ValueError('Enter a note up to 500 characters.')
            note=' '.join(note.split())
            if not note.isprintable():
                raise ValueError('Check the note for invalid characters.')
            item['name']=name.strip()
            item.pop('unnamed',None)
        if item.get('unnamed') and target is None:
            raise ValueError('Attach the unnamed record to a verified contact or skip it')
        contact = attach(db,Index(db),row,item,target)
        if note:
            db.execute('''INSERT INTO claims(contact,kind,value,quote,source,stamp,state,decided)
                          VALUES (?,'detail',?,?,'profile creation',?,'accepted',CURRENT_TIMESTAMP)''',
                       (contact,note,note,enrichment.revision(db,contact)))
        reconcile(db)
        return dict(contact=contact)
