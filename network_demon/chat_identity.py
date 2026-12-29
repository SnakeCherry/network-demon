"""WhatsApp receipts. A label can suggest a contact but never establish identity."""
import hashlib
import json
import re


def signature(messages):
    # Do not persist bodies. Require informative messages on more than one day.
    return sorted({(day,hashlib.sha256((day+'\n'+body).encode()).hexdigest())
                   for day,_,body in messages if len(body.split())>=5 and len(body)>=32
                   and 'omitted' not in body.casefold() and not body.startswith(('http','>'))})


def previous(db,item):
    anchors={tuple(x) for x in item.get('anchors',[])}
    if len(anchors)<3:
        return None
    targets=set()
    for row in db.execute("SELECT contact,data,state FROM contact_imports WHERE source='whatsapp'"):
        other=json.loads(row['data'])
        if other['name'].casefold()!=item['name'].casefold():
            continue
        overlap=anchors.intersection(tuple(x) for x in other.get('anchors',[]))
        if len(overlap)>=3 and len({day for day,_ in overlap})>=2:
            if row['state']!='attached':
                return None
            targets.add(row['contact'])
    return targets.pop() if len(targets)==1 else None


def phone(item):
    return next((v for k,v in item['facts'] if k=='phone' and re.fullmatch(r'\+[1-9]\d{7,14}',v)),None)


def suggest(index,item):
    """Exact names with local labels removed first, then first name alternatives."""
    base=re.split(r'\s+[-–—]\s+|\s*\(',item['name'],maxsplit=1)[0].strip().casefold()
    if not base or phone(item):
        return [],None
    exact=[k for k,n in index.names.items() if n.casefold()==base]
    if len(exact)==1 and len(base.split())>=2:
        return exact,exact[0]
    possible=[k for k,n in index.names.items() if n.casefold().split()[:1]==base.split()[:1]]
    return possible if len(possible)<=6 else exact,None


def review_many(db, pairs):
    from . import importer
    if not isinstance(pairs,list) or not 1<=len(pairs)<=100:
        raise ValueError('Select the matches to confirm.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        index=importer.Index(db)
        seen=set()
        for pair in pairs:
            if not isinstance(pair,list) or len(pair)!=2 or any(type(x)!=int for x in pair):
                raise ValueError('Check the selected identities.')
            key,target=pair
            row=db.execute("""SELECT * FROM contact_imports WHERE id=? AND source='whatsapp'
                               AND state='pending'""",(key,)).fetchone()
            if not row or target in seen:
                raise ValueError('Check the selected matches again.')
            item=json.loads(row['data'])
            if suggest(index,item)[1]!=target:
                raise ValueError('This name no longer matches uniquely.')
            seen.add(target)
            importer.attach(db,index,row,item,target)
