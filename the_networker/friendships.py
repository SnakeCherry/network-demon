"""User-confirmed, symmetric relationships keyed by stable contact IDs."""
import json
import re
from . import store,contact_files,contact_rules,enrichment,social

LEVELS=('Acquaintances','Friends','Close friends')


def set_link(db,left,right,label):
    if type(left)!=int or type(right)!=int or left==right or label not in (*LEVELS,'Remove link',*social.STATES,social.CLEAR_DATING,social.CLEAR_ENDED):
        raise ValueError('Choose two different people and a relationship.')
    a,b=sorted((left,right))
    with db:
        db.execute('BEGIN IMMEDIATE')
        for key in (a,b):
            store.contact(db,key)
        social.apply(db,a,b,label)
    return dict(id=left)


def merge(db,keep,duplicate):
    for a,b,w,stamp in db.execute('SELECT * FROM friendships WHERE a=? OR b=?',(duplicate,duplicate)).fetchall():
        other=b if a==duplicate else a
        if other!=keep:
            db.execute('''INSERT INTO friendships VALUES (?,?,?,?)
                ON CONFLICT(a,b) DO UPDATE SET weight=excluded.weight,updated=excluded.updated
                WHERE excluded.updated>friendships.updated''',(*sorted((keep,other)),w,stamp))
    db.execute('DELETE FROM friendships WHERE a=? OR b=?',(duplicate,duplicate))
    social.merge(db,keep,duplicate)


def add_phone(db,name,number,receipt=None):
    from . import importer,chat_identity
    if not isinstance(name,str) or not name.strip() or not name.isprintable() or len(name)>160 or not isinstance(number,str):
        raise ValueError('Enter a name and phone number.')
    region=contact_rules.load().get('region')
    def canonical(value):
        return contact_rules.phone(contact_files.normalize('phone',value),region)
    phone=canonical(number)
    if not re.fullmatch(r'\+[1-9][0-9]{7,14}',phone):
        raise ValueError('Use a phone number with its country code, such as +44.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        existing=[r['name'] for r in db.execute("""SELECT name,value FROM claims JOIN active_contacts
            ON active_contacts.id=claims.contact WHERE kind='phone' AND state='accepted'""") if canonical(r['value'])==phone]
        if existing:
            raise ValueError('Already saved for '+', '.join(existing)+'. Open that profile instead.')
        if receipt is not None:
            row=db.execute("SELECT * FROM contact_imports WHERE id=? AND source='whatsapp' AND state='pending'",(receipt,)).fetchone()
            if not row or chat_identity.phone(json.loads(row['data']))!=phone:
                raise ValueError('This chat changed. Refresh and check the number.')
        key=db.execute('INSERT INTO contacts(name) VALUES (?)',(name.strip(),)).lastrowid
        db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,decided)
            VALUES (?,'phone',?,?,'manual',?,'accepted',CURRENT_TIMESTAMP)""",
            (key,phone,phone,enrichment.revision(db,key)))
        if receipt is not None:
            importer.attach(db,importer.Index(db),row,json.loads(row['data']),key)
        importer.reconcile(db)
    return dict(id=key)


QUESTION=re.compile(r"(?:who knows (.+)|who does (.+) know|who (?:are|is) (.+?)(?:'s|’s) (close friends|friends)|who is (close friends|friends) with (.+))",re.I)


def query(db,text,*,related=None,private=False):
    """Keep explicit acquaintance questions separate from context exploration."""
    match=QUESTION.fullmatch(text.strip().rstrip('?.!'))
    if not match:
        return None
    from . import graph
    name=match[1] or match[2] or match[3] or match[6]
    kind=(match[4] or match[5] or '').lower()
    minimum={'':0,'friends':2,'close friends':3}[kind]
    ids=[int(name)] if name.isdecimal() and len(name)<16 else store.matches(db,name) or store.candidates(db,name)
    if len(ids)!=1:
        raise ValueError('Choose a unique full name or contact ID.')
    key=str(ids[0])
    person=store.contact(db,ids[0])
    data=graph.build(db)
    found={}
    statuses=social.current(db,ids[0])
    ended={str(b if a==ids[0] else a) for (a,b),s in statuses.items() if s.get('friendship')==social.ENDED}
    for edge in data['edges']:
        if edge['kind']!='connection' or key not in (edge['source'],edge['target']):
            continue
        other=edge['target'] if edge['source']==key else edge['source']
        weight=edge.get('weight',0)
        if weight>=minimum and weight>found.get(other,(-1,''))[0]:
            found[other]=(weight,edge['quote'] if weight else 'Named connection')
    from . import chat_people
    if ids[0]==chat_people.primary(db):
        for contact,value in db.execute("""SELECT contact,value FROM claims JOIN active_contacts ON contact=active_contacts.id
                WHERE kind='relationship' AND state='accepted' AND lower(value) IN ('friend','close friend')"""):
            if str(contact) in ended:
                continue
            weight=3 if value.casefold()=='close friend' else 2
            if weight>=minimum and weight>found.get(str(contact),(-1,''))[0]:
                found[str(contact)]=(weight,value)
    if not minimum:
        from . import photo_faces
        if private:
            for (a,b),row in statuses.items():
                if row.get('dating')==social.DATING:
                    other=str(b if a==ids[0] else a)
                    weight,label=found.get(other,(0,''))
                    found[other]=(max(weight,1),' · '.join(filter(None,(social.DATING,label))))
        for pair in photo_faces.pairs(db,ids[0]):
            other=str(pair['right'] if pair['left']==ids[0] else pair['left'])
            if other in ended:
                continue
            pair_status=statuses.get((pair['left'],pair['right']),{})
            if pair_status.get('dating')==social.BREAKUP and other not in found:
                continue
            evidence=photo_faces.evidence(pair)
            weight,label=found.get(other,(0,'Likely connection'))
            found[other]=(weight or photo_faces.strength(pair),label+' · '+evidence)
    if related is not None:
        related.extend(int(k) for k in sorted(found,key=lambda k:-found[k][0]))
    lines=[data['nodes'][k]['label']+' · '+found[k][1] for k in sorted(found,key=lambda k:-found[k][0])]
    return person['name']+'\n'+'\n'.join(lines) if lines else 'No matching direct relationships recorded for '+person['name']+'.'
