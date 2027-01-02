"""Read paired WhatsApp TXT/Markdown exports. Message bodies stay out of structured records."""
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import io
import json
import re
import zipfile

from . import enrichment, identity, store, conversation_store

LINE = re.compile(r'^\[(\d+/\d+/\d+, \d+:\d+:\d+ [AP]M)\] ([^:\n]{1,120}): (.+)$')
TOPICS = {
    'Interviews': r'interviews?', 'Coursework': r'coursework|assignments?|dissertations?',
    'Exams': r'exams?|revision', 'Lectures': r'lectures?',
    'Ice skating': r'ice skating|ice rink', 'Gym': r'gym|weightlifting',
    'Cooking': r'cooking|baking', 'Startups': r'start-?ups?',
    '3D design': r'3d (?:modelling|design|printing)', 'Concerts': r'concerts?|gigs?',
    'Hackathons': r'hackathons?', 'Films': r'films?|cinema|movies?',
    'Teaching': r'teaching|tutoring', 'Climbing': r'bouldering|rock climbing',

    'Photography': r'photography|photoshoot|camera|lightroom',
    'Theatre': r'theatre|theater|rehearsal|stage productions?',
    'Filmmaking': r'film ?making|cinematography',
    'Software development': r'coding|programming|hackathon|github|python',
    'AI tools': r'ai|claude|chatgpt|llms?',
    'Finance': r'finance|banking|investing',
    'Internships': r'internships?',
    'Rugby': r'rugby', 'Tennis': r'tennis', 'Football': r'football',
    'Music': r'piano|guitar|orchestra|music',
    'Travel': r'travelling|backpacking',
}
FACTS = {
    'former': r'I used to work (?:at|for) ([A-Z][\w&-]*(?: [A-Z][\w&-]*){0,3})',
    'education': r'I studied at ([A-Z][\w&-]*(?: [A-Z][\w&-]*){0,3} (?:University|College|School))',
    'met': r'We (?:first )?met at ([A-Z][\w&-]*(?: [A-Z][\w&-]*){0,3})',
    'offer': r'I can help you with (coding|interviews|photography|maths|programming|Python|finance)',

    'likes': r'I (?:really )?(?:love|enjoy|like) (tennis|rugby|football|theatre|photography|music|coding|cooking|hiking|climbing|running|swimming)',
    'past_interest': r'I (?:no longer|used to) (?:like|enjoy|play) (tennis|rugby|football|theatre|photography|music|coding|cooking|hiking|climbing|running|swimming)',
    'employer': r'I work (?:at|for) ([A-Z][\w&-]*(?: [A-Z][\w&-]*){0,3})',
    'specialism': r'I speciali[sz]e in ([\w-]+(?: [\w-]+){0,3})',
    'role': r'I (?:am|work as) an? (designer|engineer|developer|teacher|lawyer|doctor|analyst|architect|accountant|researcher)',
}


def transcript(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            def part(ext):
                entries = [e for e in archive.infolist() if e.filename.lower().endswith(ext)]
                if len(entries)!=1 or entries[0].file_size > 32*1024*1024:
                    raise ValueError('Choose one chat ZIP with one TXT and one Markdown file under 32 MiB each')
                return archive.read(entries[0]).decode('utf-8-sig')
            heading = part('.md').partition('\n')[0].strip()
            text = part('.txt')
    except (zipfile.BadZipFile, RuntimeError) as exc:
        raise ValueError('Choose an unencrypted WhatsApp ZIP') from exc
    return heading.partition(': ')[2],text


def parse(raw, *, allow_sparse=False, outgoing=None, full_text=False):
    author,text=transcript(raw)
    senders, messages = set(), []
    current=None
    for number,line in enumerate(text.splitlines(),1):
        match = LINE.fullmatch(line.replace('\u202f',' ').lstrip('\u200e'))
        if not match:
            if current is not None and line.strip():
                if re.match(r'^\[?\d+/\d+/\d+,',line.lstrip('\u200e')):
                    current=None
                else:
                    current.append(line)
            continue
        stamp, sender, body = match.groups()
        senders.add(sender)
        current=None
        if sender == author or outgoing is not None:
            day = datetime.strptime(stamp,'%m/%d/%y, %I:%M:%S %p').date().isoformat()
            current=[body]
            (messages if sender==author else outgoing).append((day,number,current))
    for turns in (messages,outgoing):
        if turns is not None:
            turns[:]=[(day,n,' '.join(parts)) for day,n,parts in turns]
    if allow_sparse and len(senders)<=1 and author:
        return author,messages if full_text else []
    if len(senders)!=2 or not messages or not author:
        raise ValueError('Expected a two-person chat with a matching sender and US timestamps')
    return author, messages


def extract(messages):
    facts, mentions = {}, defaultdict(list)
    for day,line,body in sorted(messages):
        body = re.sub(r'https?://\S+', '', body).strip()
        if not body or any(c in body for c in '“”"<>') or body.startswith(('Forwarded','>')):
            continue
        if re.match(r"^(?:now that )?I have (?:my|an) internship(?=$|[.!.,]| (?:I |at |with |for the summer))",body,re.I):
            facts['work','Internship reported'] = (day,line,'accepted')
        for kind,pattern in FACTS.items():
            match = re.fullmatch(pattern+r'[.!]?',body,0 if kind in ('employer','former','education','met') else re.I)
            if match and not re.search(r"\b(not|never|no|but|or|if|and|nothing|home|the|a|my)\b",match[1],re.I):
                facts[kind,match[1]] = (day,line,'accepted')
        for topic,words in TOPICS.items():
            if topic=='Theatre' and 'lecture theatre' in body.lower():
                continue
            if re.search(r'\b(?:'+words+r')\b',body,re.I):
                mentions[topic].append((day,line))
    for topic,hits in mentions.items():
        day,line = hits[-1]
        facts['discussion',topic] = (day,line,'accepted')
        if len(set(d for d,_ in hits))>=2 and topic in ('Photography','Theatre','Music','Tennis','Rugby','Football','Travel'):
            if not any(k in ('likes','past_interest') and v.casefold()==topic.casefold() for k,v in facts):
                facts['likes',topic] = (day,line,'pending')
    return facts


def whole_chat(messages,outgoing,timeline=None):
    from . import chat_memory
    # Replace single-message preference guesses with separate recurrence evidence.
    turns=chat_memory.ordered_turns(messages,outgoing)
    incoming=[(d,n,t) for d,n,t,received in turns if received]
    facts={key:detail for key,detail in extract(incoming).items()
           if key[0] not in ('likes','past_interest')}
    facts.update(chat_memory.from_turns(turns,timeline=timeline))
    return facts


def ingest(db,raw,target=None,confirmation=None):
    outgoing=[]
    author,messages = parse(raw,outgoing=outgoing)
    if not target:
        return dict(author=author,messages=len(messages))
    with db:
        db.execute('BEGIN IMMEDIATE')
        person = store.contact(db,target)
        timeline={}
        facts = whole_chat(messages,outgoing,timeline)
        counts = Counter()
        digest = hashlib.sha256(raw+json.dumps([target,person['name'],list(facts.items())]).encode()).hexdigest()
        if confirmation and confirmation!=digest:
            raise ValueError('Preview changed. Check sender and profile again.')
        archive=hashlib.sha256(raw).hexdigest()
        receipt=db.execute("SELECT * FROM contact_imports WHERE source='whatsapp' AND digest=?",(archive,)).fetchone()
        if receipt and (receipt['state']=='skipped' or receipt['contact'] not in (None,target)):
            raise ValueError('This chat was skipped or linked elsewhere. Check its identity in Review.')
        apply_facts(db,target,facts,counts)
        if confirmation and not receipt:
            from . import chat_identity,chat_memory
            item=dict(name=author,facts=[],anchors=chat_identity.signature(messages),
                      activity=chat_memory.summary(messages,outgoing),
                      observations=[[k,v,*details] for (k,v),details in facts.items()])
            if timeline:
                item['activity']['topics']=timeline
            created=db.execute('''INSERT INTO contact_imports(source,digest,occurrence,data,state,contact)
                       VALUES('whatsapp',?,0,?,'attached',?)''',(archive,json.dumps(item),target))
            conversation_store.index_topics(db,created.lastrowid,item)
        elif confirmation and receipt['state']=='pending':
            from . import importer
            importer.attach(db,importer.Index(db),receipt,json.loads(receipt['data']),target)
        if not confirmation:
            db.rollback()
        elif counts['accepted'] or counts['updated']:
            identity.invalidate(db,(target,target))
    return dict(author=author,messages=len(messages),counts=dict(counts),confirmation=digest,
                summary=[f'{k} · {v}' for k,v in facts])


def apply_facts(db,target,facts,counts):
    stamp = enrichment.revision(db,target)
    for (kind,value),(day,line,state) in facts.items():
        source = 'import:whatsapp'
        summary = f'{day} · TXT line {line} · {kind} · {value}'
        if kind=='recurring':
            # Retire only undecided legacy guesses based on repeated mentions.
            db.execute("""UPDATE claims SET state='stale' WHERE contact=? AND source=? AND
                         kind='likes' AND value=? AND state='pending' AND
                         (quote LIKE '%repeated topic only%' OR quote LIKE '%suggestion, check before saving%')""",
                       (target,source,value))
        if state=='pending':
            summary += ' (suggestion, check before saving)'
        if kind in ('role','employer','specialism') and enrichment.conflicts(db,dict(contact=target,kind=kind,value=value)):
            state='pending'
        if kind in ('likes','past_interest','discussion','exchange','shared_topic','recurring') and state=='accepted':
            # An extended export can contain a newer observation of the same fact.
            changed=db.execute('''UPDATE claims SET created=?,quote=? WHERE contact=? AND
                kind=? AND value=? AND source=? AND state='accepted' AND created<?''',
                (day,summary,target,kind,value,source,day))
            if changed.rowcount:
                counts['updated']+=1
                continue
        inserted = db.execute("""INSERT OR IGNORE INTO claims
            (contact,kind,value,quote,source,stamp,state,created,decided)
            VALUES(?,?,?,?,?,?,?,?,CASE WHEN ?='accepted' THEN CURRENT_TIMESTAMP END)""",
            (target,kind,value,summary,source,stamp,state,day,state))
        counts[state if inserted.rowcount else 'repeated'] += 1


def prior_lines(db,author,text):
    """Only reuse a verified prefix when the same active contact owns it."""
    rows=db.execute("""SELECT digest,contact FROM contact_imports WHERE source='whatsapp'
        AND state='attached' AND json_extract(data,'$.name')=?""",(author,))
    lines=text.splitlines()
    matches={}
    for digest,key in rows:
        from .originals import folder
        root=folder(db)
        if not root:
            break
        path=root/(digest+'.zip')
        if not path.is_file() or path.is_symlink():
            continue
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            continue
        previous=transcript(raw)[1].splitlines()
        n=len(previous)
        if n and n<len(lines) and previous==lines[:n] and LINE.fullmatch(lines[n].lstrip('\u200e').replace('\u202f',' ')):
            matches[key]=max(matches.get(key,0),n)
    return next(iter(matches.items())) if len(matches)==1 else (None,0)


def stage_batch(db,paths,context,confirmed=None,*,proposals=None,deep=None,incremental=False):
    """Stage local metadata only. Never guess a chat's owner from a display name."""
    from . import importer,chat_identity
    confirmed=confirmed or {}
    counts=Counter()
    with db:
        db.execute('BEGIN IMMEDIATE')
        index=importer.Index(db)
        for path in paths:
            if path.stat().st_size>64*1024*1024:
                raise ValueError('Chat archive exceeds 64 MiB')
            raw=path.read_bytes()
            outgoing=[]
            author,messages=parse(raw,allow_sparse=True,outgoing=outgoing)
            if not author.strip() or len(author)>240:
                raise ValueError('Invalid chat title')
            timeline={}
            prior,offset=prior_lines(db,author,transcript(raw)[1]) if incremental else (None,0)
            # Include a bounded context window for invitations and short replies.
            facts=whole_chat([m for m in messages if m[1]>offset-12],
                             [m for m in outgoing if m[1]>offset-12],timeline)
            if messages:
                day,line,_=max(messages)
                facts['exchange','WhatsApp']=(day,line,'accepted')
            phone=re.sub(r'[ ()-]','',author)
            fields=[('relationship',context)] if context else []
            if re.fullmatch(r'\+\d{8,15}',phone):
                fields.append(('phone',phone))
            digest=hashlib.sha256(raw).hexdigest()
            old=db.execute("SELECT id,contact,state,data FROM contact_imports WHERE source='whatsapp' AND digest=? AND occurrence=0",(digest,)).fetchone()
            previous=json.loads(old['data']) if old else {}
            suggested=(proposals or {}).get(digest,previous.get('proposals',[]))
            seen={(k,v.casefold()) for k,v in facts}
            # Personal details first, then repeated and recent topics. Bound the review queue.
            frequency=Counter((k,v.casefold()) for k,v,d,n in suggested)
            def priority(row):
                k,v,d,n=row
                return (k!='discussion',frequency[k,v.casefold()],d,n)
            selected=[]
            episodes=0
            for k,v,d,n in (sorted(suggested,key=priority,reverse=True) if digest in (proposals or {}) else suggested):
                episode=k in ('experience','shared_plan')
                if (episode and episodes>=2) or (not episode and len(selected)-episodes>=4):
                    continue
                if (k,v.casefold()) in seen:
                    continue
                if k=='discussion' and any(re.fullmatch(words,v,re.I) and ('discussion',topic) in facts
                                           for topic,words in TOPICS.items()):
                    continue
                facts[k,v]=(d,n,'pending')
                seen.add((k,v.casefold()))
                selected.append([k,v,d,n])
                episodes+=int(episode)
            suggested=selected
            # A quick replay retains the last deep pass. Store short proposals only.
            hints=previous.get('chat_clues')
            if hints is None or digest in (deep or {}):
                hints=chat_identity.clues(index,messages,outgoing,(deep or {}).get(digest,[]))
            deep_facts=previous.get('deep_facts',[])
            if digest in (deep or {}):
                from .deep_chat import additions
                deep_facts=additions(messages,outgoing,deep[digest],facts)
                counts['deep_suggestions']+=len(deep_facts)
            for kind,value,day,line in deep_facts:
                facts.setdefault((kind,value),(day,line,'pending'))
            from .chat_memory import summary
            activity=summary(messages,outgoing)
            if activity and timeline:
                activity["topics"]=timeline
            item=dict(name=author,facts=fields,anchors=chat_identity.signature(messages),
                      chat_clues=hints,deep_facts=deep_facts,proposals=suggested,activity=activity,
                      observations=[[k,v,*details] for (k,v),details in facts.items()])
            if old:
                if old['state']!='skipped' and (not old['contact'] or old['contact'] in index.names):
                    previous.update(activity=activity,chat_clues=hints,deep_facts=deep_facts,proposals=suggested,anchors=item['anchors'],observations=item['observations'])
                    db.execute('UPDATE contact_imports SET data=? WHERE id=?',(json.dumps(previous),old['id']))
                    conversation_store.index_topics(db,old['id'],previous)
                    if old['state']=='pending':
                        target=importer.automatic_target(index,'whatsapp',previous)
                        if target:
                            importer.attach(db,index,dict(id=old['id'],source='whatsapp'),previous,target)
                            counts['linked']+=1
                    if old['state']=='attached':
                        changes=Counter()
                        apply_facts(db,old['contact'],facts,changes)
                        if changes['accepted'] or changes['updated']:
                            identity.invalidate(db,(old['contact'],old['contact']))
                counts['repeated']+=1
                continue
            target=confirmed.get(digest) or chat_identity.previous(db,item)
            number=chat_identity.phone(item)
            if number and messages and digest not in confirmed:
                matched=index.by_key['phone',number]
                if importer.automatic_target(index,'whatsapp',item) and (not target or target in matched):
                    target=next(iter(matched))
                elif matched:
                    target=None
            if not target and not number:
                target=importer.automatic_target(index,'whatsapp',item)
            if target and digest not in confirmed and not chat_identity.supports(index,item,target):
                target=None
            if offset:
                if prior==target:
                    item['observations']=[v for v in item['observations'] if v[3]>offset]
                    item['processed_after']=offset
                else:
                    # A different or unresolved identity cannot inherit the earlier receipt.
                    full=whole_chat(messages,outgoing)
                    if messages:
                        day,line,_=max(messages)
                        full['exchange','WhatsApp']=(day,line,'accepted')
                    item['observations']=[[k,v,*details] for (k,v),details in full.items()]
            created=db.execute("""INSERT OR IGNORE INTO contact_imports(source,digest,occurrence,data)
                VALUES('whatsapp',?,0,?)""",(digest,json.dumps(item)))
            if not created.rowcount:
                counts['repeated']+=1
                continue
            conversation_store.index_topics(db,created.lastrowid,item)
            if not messages:
                counts['sparse']+=1
            if target:
                importer.attach(db,index,dict(id=created.lastrowid,source='whatsapp'),item,target)
                counts['linked']+=1
            else:
                counts['pending']+=1
    return dict(counts)
