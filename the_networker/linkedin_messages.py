"""Update individual LinkedIn conversation summaries without putting raw messages in claims."""
from collections import Counter
from contextlib import closing
import hashlib
import json
import re

from . import enrichment,graph,identity,importer,linkedin_context,store
from .export_import import LIVE

SOURCE='linkedin-messages'


def target(index,item):
    name=graph.normal(item['name'])
    matches=index.by_key['name',name]
    slug=item.get('slug')
    if slug:
        by_url=index.by_key['linkedin',slug]
        if by_url:
            if len(by_url)!=1 or (matches and not by_url.intersection(matches)):
                return None
            return next(iter(by_url))
    if len(matches)==1 and len(name.split())>=2:
        key=next(iter(matches))
        if slug and any(kind=='linkedin' and other!=slug for kind,other in index.keys[key]):
            return None
        return key
    return None


def record(db,key,item):
    source='chat:linkedin:web:'+item['thread']
    value='LinkedIn · '+str(item['count'])+(' message' if item['count']==1 else ' messages')
    if item['topics']:
        value+=' · '+', '.join(item['topics'])
    old=db.execute("SELECT id,value,state FROM claims WHERE contact=? AND source=?",(key,source)).fetchone()
    if old:
        if old['state']=='accepted' and old['value']!=value:
            db.execute("UPDATE claims SET value=?,created=CURRENT_TIMESTAMP WHERE id=?",(value,old['id']))
    else:
        db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,decided)
            VALUES(?,'discussion',?,'LinkedIn message pane',?,?,'accepted',CURRENT_TIMESTAMP)""",
            (key,value,source,enrichment.revision(db,key)))
    if item.get('headline'):
        src='linkedin:headline:'+item['thread']
        label='LinkedIn headline · '+item['headline']
        previous=db.execute("SELECT state,value FROM claims WHERE contact=? AND source=?",(key,src)).fetchone()
        if not previous:
            db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,decided)
                VALUES(?,'detail',?,?,?,?, 'accepted',CURRENT_TIMESTAMP)""",
                (key,label,item['headline'],src,enrichment.revision(db,key)))
        elif previous['state']=='accepted' and previous['value']!=label:
            db.execute("""UPDATE claims SET value=?,quote=?,created=CURRENT_TIMESTAMP
                          WHERE contact=? AND source=? AND state='accepted' AND value='LinkedIn headline · '||quote""",
                       (label,item['headline'],key,src))
    identity.invalidate(db,(key,key))


def import_thread(db,index,data):
    name=' '.join(data['name'].split())
    messages=data['messages']
    if not name or len(name)>160 or not messages or not all(isinstance(m,str) for m in messages):
        raise ValueError('Missing conversation details')
    if data.get('group') or ',' in name:
        return 'groups'
    key=hashlib.sha256(data['thread'].encode()).hexdigest()
    slug=linkedin_context.profile(data.get('profile','').split('?')[0].split('#')[0])
    old=db.execute('SELECT data FROM contact_imports WHERE source=? AND digest=?',(SOURCE,key)).fetchone()
    prior=json.loads(old[0]) if old else {}
    n=prior.get('count',0)
    if n>len(messages) or hashlib.sha256(json.dumps(messages[:n]).encode()).hexdigest()!=prior.get('fingerprint'):
        n=0
    text=re.sub(r'https?://\S+',' ','\n'.join(messages[n:]))
    known=set(prior.get('topics',[])) if n else set()
    topics=[label for label,pattern in linkedin_context.TOPICS.items()
            if label in known or re.search(r'\b(?:'+pattern+r')\b',text,re.I)]
    facts=[['website','https://www.linkedin.com/in/'+slug]] if slug else []
    item=dict(name=name,slug=slug,thread=key,count=len(messages),topics=topics,facts=facts,
              fingerprint=hashlib.sha256(json.dumps(messages).encode()).hexdigest())
    headline=' '.join(data.get('headline','').split())
    if (headline and len(headline)<=500 and headline!=name and
            not re.match(r'^(?:active (?:now|today|yesterday|[0-9])|online$|offline$|available on mobile)',headline,re.I)):
        item['headline']=headline
    elif prior.get('headline'):
        item['headline']=prior['headline']
    if data.get('senders'):
        item['attribution']=hashlib.sha256(json.dumps(data['senders']).encode()).hexdigest()
    with db:
        db.execute('BEGIN IMMEDIATE')
        old=db.execute('SELECT * FROM contact_imports WHERE source=? AND digest=?',(SOURCE,key)).fetchone()
        contact=target(index,item)
        if old:
            before=json.loads(old['data'])
            if old['state']=='skipped' or before==item:
                return 'duplicates'
            if old['state']=='attached':
                if (before.get('slug')!=slug or before['name']!=name or
                        (contact and contact!=old['contact'])):
                    return 'conflicts'
                contact=old['contact']
                store.contact(db,contact)
                record(db,contact,item)
            db.execute('UPDATE contact_imports SET data=? WHERE id=?',(json.dumps(item),old['id']))
            rid=old['id']
        else:
            rid=db.execute("INSERT INTO contact_imports(source,digest,occurrence,data) VALUES(?,?,0,?)",
                           (SOURCE,key,json.dumps(item))).lastrowid
        if contact and (not old or old['state']=='pending'):
            importer.attach(db,index,dict(id=rid,source=SOURCE),item,contact)
        return 'linked' if contact else 'pending'


def run(paths,ledger=LIVE):
    if not paths:
        return
    ledger.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    counts=Counter()
    with closing(store.connect(ledger)) as db:
        index=importer.Index(db)
        for path in paths:
            try:
                if path.is_symlink():
                    raise ValueError('Unexpected symbolic link')
                counts[import_thread(db,index,json.loads(path.read_text()))]+=1
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                counts['failed']+=1
    print(f"LinkedIn · {counts['linked']} updated, {counts['pending']} in Review, "
          f"{counts['duplicates']} unchanged, {counts['groups']} groups skipped, "
          f"{counts['conflicts']} identity changes skipped, {counts['failed']} failed.")
    return counts
