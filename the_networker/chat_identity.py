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
    for row in db.execute("SELECT contact,data,state FROM contact_imports WHERE source='whatsapp' AND (contact IS NULL OR contact IN (SELECT id FROM active_contacts))"):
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


def base_name(label):
    return re.split(r'\s+[-–—]\s+|\s*\(',label,maxsplit=1)[0].strip().casefold()


def clues(index,incoming,outgoing,results):
    """Retain only directory names supported by a direct introduction or greeting."""
    from . import deep_chat
    if not incoming:
        return []
    names=set()
    for name in index.names.values():
        base=base_name(name)
        if base:
            names.update((base,base.split()[0]))
    predictions={(k,v.casefold(),n) for k,v,_,n in results if k in ('self_name','addressed_name')}
    found={}
    for kind,turns,prefix in [('self_name',incoming,deep_chat.INTRO),
                              ('addressed_name',outgoing,deep_chat.GREETING)]:
        for day,line,body in turns:
            body=body.strip()
            match=re.match(prefix,body,re.I)
            if not match or deep_chat.SKIP.search(body):
                continue
            tail=body[match.end():]
            words=tail.split()
            for length in (3,2,1):
                if len(words)<length:
                    continue
                value=' '.join(words[:length]).rstrip(',.!?')
                name=value.casefold()
                if name not in names or not deep_chat.NAME.fullmatch(value):
                    continue
                if name in ('will','may','hope','summer','rose','good','all','there','guys','thanks','mate','love'):
                    continue
                model=(kind,name,line) in predictions
                if kind=='self_name' and not model and not re.match(r"^(?:my name is|this is|it['’]s) ",match[0],re.I):
                    continue
                if kind=='self_name' and not re.match(r"^(?:[,!.?]|$| (?:from|here|and i|at)\b)",tail[len(value):],re.I):
                    continue
                key=kind,name
                if key not in found or model:
                    found[key]=[kind,name,day,model]
                break
    return list(found.values())


def conflict(item):
    names={v for _,v,_,_ in item.get('chat_clues',[])}
    if not phone(item):
        names.add(base_name(item['name']))
    return len({n.split()[0] for n in names if n})>1 or len({n for n in names if ' ' in n})>1


def suggest(index,item):
    """Context narrows a manual search. Only full export labels qualify for bulk review."""
    base=base_name(item['name'])
    hints=[v for _,v,_,_ in item.get('chat_clues',[])]
    if conflict(item):
        return [],None
    if phone(item):
        if not hints:
            return [],None
        base=''
    if not base and not hints:
        return [],None
    query=max([base,*hints],key=len)
    exact=[k for k,n in index.names.items() if n.casefold()==query]
    if ' ' in query and exact:
        return exact,exact[0] if len(exact)==1 and query==base else None
    possible=[k for k,n in index.names.items() if n.casefold().split()[:1]==query.split()[:1]]
    return possible if len(possible)<=6 else exact,None


def supports(index,item,target):
    name=base_name(index.names.get(target,''))
    return not conflict(item) and all(v==name or v==name.partition(' ')[0]
                                      for _,v,_,_ in item.get('chat_clues',[]))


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
