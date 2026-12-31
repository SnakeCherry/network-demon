"""Bind a reviewed connection to a primary key. Names are display values only."""
from collections import defaultdict
import json


def resolve(db,person,name,target=None):
    if target is None:
        matches=db.execute('SELECT id FROM active_contacts WHERE name=? COLLATE NOCASE',(name,)).fetchall()
        target=matches[0][0] if len(matches)==1 else None
    if type(target)!=int or person==target or not db.execute(
            'SELECT 1 FROM active_contacts WHERE id=? AND name=? COLLATE NOCASE',(target,name)).fetchone():
        raise ValueError('Choose another saved person. Check their name and profile.')
    return target


def bind(db,claim,target):
    db.execute("""INSERT INTO claim_targets(claim,target) VALUES(?,?)
        ON CONFLICT(claim) DO UPDATE SET target=excluded.target""",(claim,target))


def migrate(db):
    """Resolve old claims once at their first accepted journal version, never by today's names."""
    pending={k for k, in db.execute("""SELECT id FROM claims c WHERE c.kind='connection'
        AND c.state='accepted' AND NOT EXISTS (SELECT 1 FROM claim_targets t WHERE t.claim=c.id)""")}
    if not pending:
        return
    # Journal IDs order changes even if several were made inside one millisecond.
    names,people=defaultdict(set),{}
    targets={}
    merges=dict(db.execute('SELECT old,kept FROM merges'))
    for origin,raw,baseline in db.execute("""SELECT origin,payload,baseline FROM evidence_versions
            WHERE origin='contacts' OR (origin='claims' AND payload->>'kind'='connection'
            AND payload->>'state'='accepted') ORDER BY id"""):
        row=json.loads(raw)
        key=row['id']
        if origin=='contacts':
            if key in people:
                names[people[key]].discard(key)
            people[key]=row['name'].casefold()
            names[people[key]].add(key)
        elif key in pending and key not in targets:
            choices=names[row['value'].casefold()]
            # A baseline predates the reliable history. Leave it for manual review.
            target=next(iter(choices)) if len(choices)==1 and not baseline else None
            while target in merges:
                target=merges[target]
            targets[key]=target if target!=row['contact'] else None
    for claim in pending:
        bind(db,claim,targets.get(claim))


def confirm(db,person,claim,target,expected):
    from . import identity
    with db:
        db.execute('BEGIN IMMEDIATE')
        if type(claim)!=int or type(person)!=int or not db.execute("""
                SELECT 1 FROM claims c JOIN active_contacts a ON a.id=c.contact
                LEFT JOIN claim_targets t ON c.id=t.claim
                WHERE c.id=? AND c.contact=? AND c.kind='connection' AND c.state='accepted'
                AND t.target IS NULL""",(claim,person)).fetchone():
            raise ValueError('This connection changed. Refresh the profile.')
        if type(target)!=int:
            raise ValueError('Choose a saved person.')
        bind(db,claim,resolve(db,person,expected,target))
        identity.invalidate(db,(person,target))
    return dict(saved=True)
