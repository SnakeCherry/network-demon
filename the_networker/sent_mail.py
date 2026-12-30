"""Import sent-message evidence. No attachments, full bodies or inferred friendships."""
from contextlib import closing
from collections import Counter
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
import hashlib
import json
import mailbox
import re
from . import enrichment, importer, identity, mail_originals


def display(label):
    label=' '.join(label.split())
    label=re.sub(r'\s*\((?:student|staff)\)$','',label,flags=re.I)
    if label.count(',')==1:
        surname,first=label.split(',')
        label=first.strip()+' '+surname.strip()
    return label.title() if label.isupper() else label


def normalized(name):
    name=re.sub(r'\s*\([^()]*\)$','',name.strip().lower())
    name=re.sub(r'^(dr|professor|prof|canon)\.? +','',name)
    return ' '.join(re.sub(r"\b(?:[a-z]\.)+","",name).replace('-',' ').split())


def signature(message):
    body=message.get_body(preferencelist=('plain',))
    if not body:
        return {}
    lines=[line.strip(' >\t') for line in body.get_content().splitlines() if line.strip(' >\t')]
    roles={}
    for signer,title in zip(lines,lines[1:]):
        if len(title)>105 or not re.fullmatch(r"[\w &,.'’/()-]+",title):
            continue
        if re.search(r'\b(?:prof(?:essor)?|president|chair|lecturer|officer|director|administrator|manager|fellow|coordinator|secretary|treasurer|head of)\b',title,re.I):
            roles.setdefault(normalized(signer),title)
    return roles


def shared(address,name):
    return bool(re.search(r'\b(?:office|team|department|group|support|society|services|lab|director|principal|newsletter|adviser|room|club|president|voice|head|entrepreneurs|events|jcr|ugoffice|reception|servicedesk|cluster|sciencesdir|assistan)\b',name,re.I)
                or re.match(r'^(?:president|print|info|contact|support|admin|sales|office|team|help|enquiries|datarequest)[.@]',address))


def resolve(idx,address,item):
    action,ids=idx.candidates(item)
    emails=idx.by_key['email',address]
    if emails:
        if len(emails)==1 and (item.get('unnamed') or (set(ids)==emails and
                normalized(idx.names[next(iter(emails))])==normalized(item['name']))):
            return 'match',list(emails)
        return 'review',ids
    if item.get('unnamed'):
        return 'review',ids
    name=normalized(item['name'])
    parts=name.split()
    if len(parts)<2:
        return 'review',ids
    local=normalized(address.split('@')[0].replace('.',' ')).split()
    aliases={'chris':'christopher','steve':'stephen','will':'william','ed':'edward','yuvi':'yuvraj'}
    first=aliases.get(parts[0],parts[0])
    compatible={' '.join([first,*parts[1:]]),name}
    matches=[k for k,n in idx.names.items() if normalized(n) in compatible]
    if matches:
        item['possible']=matches
        key=matches[0]
        if (len(matches)==1 and not set(ids)-set(matches) and not idx.facts[key]['email']
                and not idx.pending_names.get(('email',address)) and len(local)>1
                and local[0] in (first,parts[0]) and local[-1]==parts[-1]):
            return 'match',matches
        return 'review',matches
    if ids:
        return 'review',ids
    bare=[k for k,n in idx.names.items() if normalized(n)==parts[0]]
    if bare:
        item['possible']=bare
        return 'review',bare
    return action,ids


def role_hint(message):
    body=message.get_body(preferencelist=('plain',))
    if not body:
        return ''
    text=re.split(r'(?im)^(?:>|from:|on .+ wrote:|--+)',body.get_content()[:5000])[0]
    match=re.search(r"(?im)^(?:as (?:the )?|in your role as (?:the )?|you are (?:the )?)(president|chair|treasurer|secretary|director|head|founder|manager|coordinator|captain|vice president) (of|at|for) ([^,.!?\n<>@]{3,100})[,.\n]",text)
    if match:
        return ' '.join(' '.join(match.groups()).split())
    match=re.search(r'(?im)^you (?:run|lead) ([^,.!?\n<>@]{3,100})[,.]',text)
    return 'Runs '+match[1].strip() if match else ''


def record(db,key,events):
    stamp=enrichment.revision(db,key)
    identity.invalidate(db,(key,key))
    for event in events:
        if event.get('summary'):
            save_summary(db,key,event,stamp)
        for origin,value in event['roles']:
            source='import:sent-mail:'+origin+':'+event['digest']
            state='accepted' if origin in ('signature','directory') else 'pending'
            if db.execute("""SELECT 1 FROM claims WHERE contact=? AND kind='role' AND value=?
                             AND source LIKE 'import:sent-mail:%'""",(key,value)).fetchone():
                continue
            quote=event['day']+' · '+origin+' · '+event['recipient']+' · '+value
            db.execute("""INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
                VALUES (?,'role',?,?,?,?,?,?,CASE WHEN ?='accepted' THEN CURRENT_TIMESTAMP END)""",
                (key,value,quote,source,stamp,state,event['day'],state))


def read(path,counts,inputs=None,originals=None):
    people={}
    with closing(mailbox.mbox(path,create=False)) as box:
        for i in box.iterkeys():
            counts['messages']+=1
            m=BytesParser(policy=policy.default).parsebytes(box.get_bytes(i))
            try:
                day=parsedate_to_datetime(str(m['date'])).date().isoformat()
            except (ValueError,TypeError,OverflowError):
                counts['invalid_date']+=1
                continue
            owners={a.addr_spec.casefold() for h in m.get_all('from',[]) for a in h.addresses}
            recipients=[a for k in ('to','cc','bcc') for h in m.get_all(k,[]) for a in h.addresses]
            signatures=signature(m)
            hint=role_hint(m) if len(recipients)==1 else ''
            plain=m.get_body(preferencelist=('plain',))
            greeting=plain.get_content().strip().split('\n',1)[0][:180] if plain else ''
            subject=' '.join(str(m.get('subject') or '(No subject)').split())[:240]
            mid=str(m.get('message-id') or (str(m['date'])+subject))
            digest=hashlib.sha256(mid.encode()).hexdigest()
            if originals is not None:
                originals[digest]=mail_originals.extract(m,recipients,day)
            if inputs is not None:
                from .mail_analysis import evidence
                data=evidence(m,recipients)
                if data:
                    inputs[digest]=data
            for a in recipients:
                address=a.addr_spec.casefold()
                if address in owners or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',address) or re.search(r'(?:no[._-]?reply|do[._-]?not[._-]?reply|^notifications?@)',address):
                    counts['excluded']+=1
                    continue
                name=display(a.display_name)
                if shared(address,name):
                    counts['shared_events']+=1
                    continue
                if not name or '@' in name:
                    name=address
                person=people.setdefault(address,dict(name=name,facts=[['email',address]],mail={}))
                if name!=address and person['name']==address:
                    person['name']=name
                title=signatures.get(normalized(name)) if len(name.split())>=2 else None
                roles=[]
                if title:
                    roles.append(('signature',title))
                elif hint:
                    roles.append(('context',hint))
                elif len(name.split())>=2 and re.match(r'^(Dear|Hi) ',greeting,re.I):
                    surname=re.escape(name.split()[-1])
                    if re.search(r'\bProfessor (?:'+re.escape(name)+r'|'+surname+r')\b',greeting,re.I):
                        roles.append(('greeting','Professor'))
                if re.search(r'\(student\)\s*$',a.display_name,re.I):
                    roles.append(('directory','Student'))
                person['mail'][digest]=dict(day=day,digest=digest,recipient=name,roles=roles)
    if not counts['messages']:
        raise ValueError('Select the mbox file inside the exported Sent Items folder.')
    return people


def run(db,path,apply=False,*,confirmation=None,lock=None):
    """Preview or apply a local export. Never hold the database lock during inference."""
    from contextlib import nullcontext
    from . import mail_analysis
    lock=lock or nullcontext()
    counts=Counter()
    with open(path,'rb') as stream:
        file_hash=hashlib.file_digest(stream,'sha256').hexdigest()
    inputs={}
    originals={}
    people=read(path,counts,inputs,originals)
    counts['recipients']=len(people)
    jobs={}
    with lock:
        preview=_store(db,people,counts.copy(),False,inputs,jobs,{})
    token=hashlib.sha256((file_hash+preview['confirmation']).encode()).hexdigest()
    if not apply:
        return dict(preview,confirmation=token)
    if confirmation is not None and confirmation!=token:
        raise ValueError('The export or matches changed. Preview again.')
    results=mail_analysis.analyse(jobs)
    with lock:
        return _store(db,people,counts,True,inputs,{},results,preview['confirmation'],originals)


def _store(db,people,counts,apply,inputs,jobs,results,expected=None,originals=None):
    plan=[]
    def analyse(events):
        for event in events:
            digest=event['digest']
            if digest not in inputs:
                continue
            jobs[digest]=inputs[digest]
            if not apply:
                continue
            if digest not in results:
                event['retry']=True
            elif results[digest]:
                event['summary']=results[digest]
                event['automatic']=True
                counts['profile_summaries']+=1

    with db:
        db.execute('BEGIN IMMEDIATE')
        idx=importer.Index(db)
        for address,original in people.items():
            # attach() may modify the candidate during preview.
            item=json.loads(json.dumps(original))
            digest=hashlib.sha256(address.encode()).hexdigest()
            old=db.execute("SELECT * FROM contact_imports WHERE source='sent-mail' AND digest=?",(digest,)).fetchone()
            if old:
                plan.append((digest,old['state'],old['contact'],old['data']))
                if old['state']=='skipped' or (old['contact'] and old['contact'] not in idx.names):
                    counts['skipped']+=1
                    continue
                previous=json.loads(old['data'])
                new=[v for k,v in item['mail'].items() if k not in previous['mail'] or
                     (previous['mail'][k].get('retry') and not previous['mail'][k].get('summary') and k in inputs)]
                if not new:
                    counts['repeated']+=1
                    continue
                analyse(new)
                previous['mail'].update({e['digest']:e for e in new})
                db.execute('UPDATE contact_imports SET data=? WHERE id=?',(json.dumps(previous),old['id']))
                if old['contact']:
                    record(db,old['contact'],new)
                counts['updated']+=1
                continue
            name=item['name']
            if name==address:
                item['unnamed']=True
            action,ids=resolve(idx,address,item)
            plan.append((digest,action,ids))
            analyse(item['mail'].values())
            key=db.execute("INSERT INTO contact_imports(source,digest,occurrence,data) VALUES ('sent-mail',?,0,?)",
                           (digest,json.dumps(item))).lastrowid
            if action in ('create','match'):
                importer.attach(db,idx,dict(id=key,source='sent-mail'),item,ids[0] if ids else None)
                counts[action]+=1
            else:
                counts['review']+=1
        token=hashlib.sha256(json.dumps([people,plan,jobs],sort_keys=True).encode()).hexdigest()
        if expected and expected!=token:
            raise ValueError('The matches changed during analysis. Preview again.')
        counts['messages_to_analyse']=len(jobs)
        if apply:
            links={hashlib.sha256(address.encode()).hexdigest():item['mail'] for address,item in people.items()}
            counts['originals_saved']=mail_originals.retain(db,links,originals)
            counts['analysis_failed']=len(jobs.keys()-results.keys())
            counts['summarised_messages']=sum(bool(v) for v in results.values())
        result=dict(confirmation=token,counts=dict(counts),awaiting_review=db.execute("SELECT count(*) FROM contact_imports WHERE state='pending'").fetchone()[0])
        if not apply:
            db.rollback()
        return result


def save_summary(db,key,event,stamp):
    """Each reviewed sentence belongs to a particular recipient and message."""
    kind,value=event['summary']
    return db.execute("""INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
        VALUES (?,?,?,?,?,?,'accepted',?,CURRENT_TIMESTAMP)""",
        (key,kind,value,'Sent mail · '+event['day']+' · '+value,
         ('import:sent-mail:auto:' if event.get('automatic') else 'import:sent-mail:summary:')+event['digest'],stamp,event['day'])).rowcount


def annotate(db,summaries,apply=False):
    """Backfill reviewed paraphrases without retaining raw bodies or changing identity links."""
    counts=Counter()
    with db:
        db.execute('BEGIN IMMEDIATE')
        for receipt,items in summaries.items():
            row=db.execute("SELECT * FROM contact_imports WHERE id=? AND source='sent-mail'",(receipt,)).fetchone()
            if not row or row['state'] not in ('pending','attached'):
                raise ValueError('Recheck the mail import before saving.')
            data=json.loads(row['data'])
            key=row['contact']
            if key and not db.execute('SELECT 1 FROM active_contacts WHERE id=?',(key,)).fetchone():
                raise ValueError('Contact has changed.')
            changed=False
            for digest,(kind,value) in items.items():
                event=data['mail'][digest]
                if kind not in ('email_context','email_topic') or not 1<=len(value)<=420 or not value.isprintable():
                    raise ValueError('Check the email summary.')
                if 'summary' in event:
                    if event['summary']!=[kind,value]:
                        raise ValueError('Review the existing summary first.')
                    continue
                event['summary']=[kind,value]
                changed=True
                if key:
                    counts[kind]+=save_summary(db,key,event,enrichment.revision(db,key))
                else:
                    counts['pending']+=1
            if changed:
                db.execute('UPDATE contact_imports SET data=? WHERE id=?',(json.dumps(data),receipt))
                if key:
                    identity.invalidate(db,(key,key))
                    counts['linked']+=1
        if not apply:
            db.rollback()
    return dict(counts)
