"""Local, replay-safe address book import. One transaction per invocation."""
import hashlib
import json
import re
from collections import Counter, defaultdict

from . import contact_files, enrichment, graph, identity, lookup, store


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
        self.by_key = defaultdict(set)
        self.keys = defaultdict(set)
        self.facts = defaultdict(lambda: defaultdict(set))
        for key, person in store.network_profiles(db).items():
            facts = [(e['kind'], e['value']) for e in lookup.evidence(person)
                     if e['kind'] in ('email','website','phone','role','employer','former','affiliation','connected_on')]
            self.add(key, person['name'], facts)

    def add(self, key, name, facts):
        for token in tokens(name, facts):
            self.by_key[token].add(key)
            self.keys[key].add(token)
        for kind,value in facts:
            if kind in ('employer','former'):
                kind = 'affiliation'
            self.facts[key][kind].add(graph.normal(contact_files.normalize(kind,value)))

    def candidates(self, item):
        keys = set(tokens(item['name'],item['facts']))
        matches = set().union(*(self.by_key[k] for k in keys))
        if not matches:
            return 'create', []
        if len(matches)==1:
            key = next(iter(matches))
            shared = {k for k,v in keys & self.keys[key]}
            if 'name' in shared and shared & STRONG:
                for kind,value in item['facts']:
                    known = self.facts[key][kind]
                    if known and graph.normal(value) not in known:
                        return 'conflict', [key]
                return 'match', [key]
        return 'ambiguous', sorted(matches)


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
    index.add(key, store.contact(db,key)['name'],accepted)
    db.execute("UPDATE contact_imports SET state='attached',contact=? WHERE id=?", (key,row['id']))
    return key


def run(db, files, apply=False, details=False):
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
                data = json.dumps(item,sort_keys=True)
                digest = hashlib.sha256(data.encode()).hexdigest()
                # Identical name-only rows might be different people. Preserve multiplicity
                # within a file while making a replay of the same file idempotent.
                occurrence = 0
                if not any(k in STRONG for k,_ in tokens(item['name'],item['facts'])):
                    seen[source,path,digest] += 1
                    occurrence = seen[source,path,digest]
                inserted = db.execute("""INSERT INTO contact_imports(source,digest,occurrence,data)
                    VALUES (?,?,?,?) ON CONFLICT(source,digest,occurrence) DO NOTHING""",
                    (source,digest,occurrence,data))
                if not inserted.rowcount:
                    counts['repeated'] += 1
                    continue
                row = dict(id=inserted.lastrowid,source=source)
                action,candidates = index.candidates(item)
                counts[action] += 1
                if details:
                    issues.append(dict(info,**item,action=action,candidates=candidates))
                if action in ('create','match'):
                    attach(db,index,row,item,candidates[0] if candidates else None)
        if not counts['rows']:
            raise ValueError('No contact rows')
        result = graph.build(db)
        companies = Counter()
        pairs = {(e['source'],e['target']) for e in result['edges'] if e['target'].startswith('company:')}
        companies.update(org for _,org in pairs)
        report = dict(applied=apply, counts=dict(counts), details=issues,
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
        reason, ids = index.candidates(item)
        yield dict(id=row['id'],source=row['source'],**item,reason=reason,
                   candidates=[dict(id=k,name=store.contact(db,k)['name'],
                                    fields={f:sorted(v) for f,v in index.facts[k].items() if v}) for k in ids])


def resolve(db, key, target=None, skip=False):
    with db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute("SELECT * FROM contact_imports WHERE id=? AND state='pending'",(key,)).fetchone()
        if not row:
            raise ValueError('Choose a pending import ID')
        if skip:
            db.execute("UPDATE contact_imports SET state='skipped' WHERE id=?", (key,))
            return dict(skipped=key)
        return dict(contact=attach(db,Index(db),row,json.loads(row['data']),target))
