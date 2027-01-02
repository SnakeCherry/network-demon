"""Read-only, desktop-only timeline derived from verified conversation originals."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from . import chat_memory,originals,recaps,store,whatsapp

LINKEDIN=Path.home()/'Downloads'/'LinkedIn Conversations'
RULES=[
    ('First meeting',r'we (?:first )?met (?:at|in|through|during|on) (.+)'),
    ('Mutual contact',r'(?:we both know|we both met) (.+)'),
    ('Shared experience',r'we (?:went to|worked on|played|attended|finished|visited|did|had) (.+)'),
    ('Relationship change',r'we (became friends|lost touch|reconnected|started working together|became flatmates|got back in touch)'),
    ('Promise',r"(?:i will|i'll|i promise to) ((?:send|share|introduce|check|call|email|forward|follow up|ask|review|get back|bring)\b.+)"),
    ('Request',r'(?:could|can|would) you (.+)'),
    ('Former interest',r'i (?:used to like|no longer enjoy|stopped playing|used to play) (.+)'),
    ('Interest',r"i (?:really )?(?:like|love|enjoy|am into) (.+)"),
    ('Ambition',r"i (?:want to|hope to|am aiming to|plan to|am looking to) (.+)"),
    ('Work',r'i (?:now work at|work at|work for|just joined|started my new job at|started working at|left|used to work at) (.+)'),
    ('Education',r'i (?:study at|studied at|graduated from|started studying at|am studying at) (.+)'),
    ('Personal detail',r'i (?:live in|moved to|grew up in|am from) (.+)'),
]
PATTERNS=[(kind,re.compile(pattern,re.I)) for kind,pattern in RULES]


def classify(body,speaker):
    clean=' '.join(body.replace('’',"'").split())
    if len(clean)>320 or recaps.PRIVATE.search(clean) or chat_memory.UNSAFE.search(clean):
        return
    clean=re.sub("^I'm ","I am ",clean,flags=re.I)
    if re.search(r"\b(?:not|never|didn't|won't|can't|unless|but|wrong chat|instead)\b",clean,re.I):
        return
    for kind,pattern in PATTERNS:
        if kind=='Former interest' and speaker!='Contact':
            continue
        if kind not in ('Promise','Request') and speaker!='Contact':
            continue
        if '?' in clean and kind!='Request':
            continue
        if pattern.fullmatch(clean.rstrip('.!?')):
            return kind


def timeline(db,key,linkedin=LINKEDIN,*,turns=None):
    person=store.contact(db,key)
    rows=list(db.execute("""SELECT id,digest,source,data FROM contact_imports
        WHERE contact=? AND state='attached' AND source IN ('whatsapp','linkedin-messages')
        ORDER BY id DESC""",(key,)))
    wanted={row['digest']:row['id'] for row in rows if row['source']=='whatsapp'}
    found=set()
    highlights={}
    topics=Counter()
    seen=set()
    def add(channel,receipt,day,line,text,speaker):
        body=' '.join(text.split())
        marker=channel,day,speaker,body.casefold()
        if not body or marker in seen or recaps.PRIVATE.search(body) or chat_memory.UNSAFE.search(body):
            return
        seen.add(marker)
        if turns is not None and speaker in ("Contact","You"):
            turns.append(dict(source=channel,receipt=receipt,day=day,line=line,speaker=speaker,quote=body))
        topics.update(chat_memory.labels(body,whatsapp.TOPICS))
        kind=classify(body,speaker)
        if kind:
            highlights[marker]=dict(kind=kind,speaker=speaker,day=day,line=line,
                                    source=channel,receipt=receipt,quote=body)
    for digest,raw in originals.archives(db,wanted):
        outgoing=[]
        try:
            _,incoming=whatsapp.parse(raw,outgoing=outgoing)
        except ValueError:
            continue
        found.add(wanted[digest])
        for day,line,text,received in chat_memory.ordered_turns(incoming,outgoing):
            add('WhatsApp',wanted[digest],day,line,text,'Contact' if received else 'You')
    for row in rows:
        if row['source']!='linkedin-messages':
            continue
        path=linkedin/(row['digest']+'.json')
        try:
            if path.is_symlink() or path.stat().st_size>64*1024*1024:
                continue
            data=json.loads(path.read_text())
            item=json.loads(row['data'])
            messages=data['messages']
            if data.get('group') or hashlib.sha256(json.dumps(messages).encode()).hexdigest()!=item['fingerprint']:
                continue
            found.add(row['id'])
            senders=data.get('senders',[])
            if (data.get('name')!=item['name'] or
                    hashlib.sha256(json.dumps(senders).encode()).hexdigest()!=item.get('attribution')):
                senders=[]
            for i,text in enumerate(messages):
                who=senders[i] if i<len(senders) else ''
                speaker='Contact' if who and who.casefold()==data['name'].casefold() else 'You' if who=='You' else 'Unknown'
                add('LinkedIn',row['id'],'',i+1,text,speaker)
        except (ValueError,KeyError,OSError,TypeError,AttributeError):
            continue
    ordered=sorted(highlights.values(),key=lambda h:(h['day'],h['receipt'],h['line']),reverse=True)
    counts=Counter(h['kind'] for h in ordered[:100])
    return dict(name=person['name'],topics=[t for t,n in topics.most_common(6)],counts=counts,
                items=ordered[:100],missing=len(rows)-len(found),archives=len(found))
