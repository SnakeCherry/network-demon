"""Explicit, symmetric relationship decisions separate from co-appearance evidence."""
import json
from . import identity

DATING = 'Dating'
BREAKUP = 'No longer dating'
ENDED = 'No longer friends'
STATES = {DATING:'dating', BREAKUP:'dating', ENDED:'friendship'}
CLEAR_DATING = 'Clear dating status'
CLEAR_ENDED = 'Clear friendship history marker'


def current(db, focus=None):
    pairs = {}
    for a,b,kind,label,updated,quote,original in db.execute("""
            SELECT s.* FROM pair_status s JOIN active_contacts x ON s.a=x.id
            JOIN active_contacts y ON s.b=y.id WHERE ? IS NULL OR s.a=? OR s.b=?
            ORDER BY s.a,s.b,s.kind""",(focus,focus,focus)):
        row=pairs.setdefault((a,b),dict(left=a,right=b))
        row[kind]=label
        row[kind+'Date']=updated[:10]
        if quote:
            row[kind+'Quote']=quote
    return pairs


def revisions(db):
    """One version per pair, including when the last action cleared a decision."""
    tokens={}
    for locator,eid,removed in db.execute("""SELECT locator,max(id),retired_at IS NOT NULL
          FROM evidence_versions WHERE origin IN ('friendships','pair_status')
          GROUP BY origin,locator ORDER BY max(id)"""):
        a,b=json.loads(locator)[:2]
        key=f'{a}:{b}'
        tokens[key]=tokens.get(key,'')+str(eid)+('d' if removed else 'a')
    return tokens


def revision(db,ids):
    return revisions(db).get('{}:{}'.format(*sorted(ids)),'')


def apply(db,a,b,label,*,quote=None,original=None):
    """The caller validates IDs and owns the transaction. No scoring code calls this."""
    from .friendships import LEVELS
    if label in (CLEAR_DATING,CLEAR_ENDED):
        kind='dating' if label==CLEAR_DATING else 'friendship'
        db.execute('DELETE FROM pair_status WHERE a=? AND b=? AND kind=?',(a,b,kind))
    elif label in STATES:
        if label==ENDED:
            db.execute('DELETE FROM friendships WHERE a=? AND b=?',(a,b))
        db.execute("""INSERT INTO pair_status(a,b,kind,label,quote,original_claim) VALUES(?,?,?,?,?,?)
            ON CONFLICT(a,b,kind) DO UPDATE SET label=excluded.label,updated=excluded.updated,
            quote=excluded.quote,original_claim=excluded.original_claim
            WHERE pair_status.label<>excluded.label""",(a,b,STATES[label],label,quote,original))
    elif label=='Remove link':
        db.execute('DELETE FROM friendships WHERE a=? AND b=?',(a,b))
    elif label in LEVELS:
        db.execute("DELETE FROM pair_status WHERE a=? AND b=? AND kind='friendship'",(a,b))
        db.execute("""INSERT INTO friendships(a,b,weight) VALUES (?,?,?)
            ON CONFLICT(a,b) DO UPDATE SET weight=excluded.weight,updated=CURRENT_TIMESTAMP""",
            (a,b,LEVELS.index(label)+1))
    else:
        raise ValueError('Choose a relationship.')
    identity.invalidate(db,(a,b))


def merge(db,keep,duplicate):
    for a,b,kind,label,updated,quote,original in db.execute(
            'SELECT * FROM pair_status WHERE a=? OR b=?',(duplicate,duplicate)).fetchall():
        other=b if a==duplicate else a
        if other==keep:
            continue
        db.execute("""INSERT INTO pair_status VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(a,b,kind) DO UPDATE SET label=excluded.label,updated=excluded.updated,
            quote=excluded.quote,original_claim=excluded.original_claim
            WHERE excluded.updated>pair_status.updated OR
            (excluded.updated=pair_status.updated AND excluded.label='No longer dating')""",
            (*sorted((keep,other)),kind,label,updated,quote,original))
    db.execute('DELETE FROM pair_status WHERE a=? OR b=?',(duplicate,duplicate))
    # A merge is not an explicit decision to restart a friendship.
    db.execute("""DELETE FROM friendships WHERE (a=? OR b=?) AND EXISTS (
        SELECT 1 FROM pair_status p WHERE p.a=friendships.a AND p.b=friendships.b
        AND p.kind='friendship')""",(keep,keep))


def suppress(db,people):
    """Hide obsolete owner-friend claims and named ties without erasing their sources."""
    from . import chat_people
    states=db.execute("""SELECT s.a,s.b,x.name,y.name,1 FROM pair_status s
        JOIN active_contacts x ON s.a=x.id JOIN active_contacts y ON s.b=y.id
        WHERE s.kind='friendship'
        UNION ALL SELECT a,b,NULL,NULL,0 FROM active_friendships""").fetchall()
    if not states:
        return
    owner=chat_people.primary(db)
    for a,b,first,second,ended in states:
        for key,other,name in ((a,b,second),(b,a,first)):
            if key not in people:
                continue
            if ended:
                people[key].setdefault('former_ids',[]).append(other)
                people[key].setdefault('former_connections',[]).append(' '.join(name.casefold().split()))
            if owner==other:
                people[key]['former_owner_friend']=True


def options(label):
    from .friendships import LEVELS
    return (DATING,BREAKUP) if label in (DATING,BREAKUP) else (*LEVELS,ENDED)


def existing(db,ids,label):
    from .friendships import LEVELS
    kind = STATES.get(label,'friendship')
    row = db.execute('SELECT label FROM pair_status WHERE a=? AND b=? AND kind=?',(*ids,kind)).fetchone()
    if row:
        return row[0]
    if kind=='friendship':
        row=db.execute('SELECT weight FROM friendships WHERE a=? AND b=?',ids).fetchone()
        if row:
            return LEVELS[row[0]-1]
    return None
