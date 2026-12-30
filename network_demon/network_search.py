"""Read-only cross-contact recall for the desktop workspace."""
import re
from collections import defaultdict
from . import lookup, store


def intent(question):
    q=' '.join(question.casefold().strip().rstrip('?.!').replace('’',"'").split())
    q=re.sub(r"^who've ", 'who have ', q)
    if re.fullmatch(r'(?:(?:what|which) (?:chats|conversations|contacts|people)|who) (?:should|could|can|do) i (?:need to )?(?:follow[ -]?up|catch up|check in)(?: on| with)?|(?:show|list)(?: me)? (?:my )?(?:suggested )?follow[ -]?ups',q):
        return 'follow',''
    if re.fullmatch(r'(?:(?:what|which) (?:common )?(?:interests|hobbies|topics) do (?:multiple contacts|my contacts|people in my network|my friends|people) (?:share|have in common)|(?:show|list)(?: me)? (?:shared|common) (?:interests|topics|hobbies)(?: across my contacts)?|what (?:interests|topics) are shared (?:by|across) (?:my |multiple )?contacts)',q):
        return 'shared',''
    timeline=re.fullmatch(r"(?:(?:show (?:me )?)?(?:the )?timeline (?:for|of)|what did i know about) #?(.+?)(?: as of (\d{4}-\d{2}-\d{2}))?",q)
    if timeline:
        return 'timeline',*timeline.groups()
    links=re.fullmatch(r"who were friends with each other as of (\d{4}-\d{2}-\d{2})",q)
    if links:
        return 'links','',links[1]
    sent=re.fullmatch(r"who did i email in (\d{4}(?:-(?:0[1-9]|1[0-2]))?)",q)
    if sent:
        return 'emailed',sent[1],None
    follow=re.fullmatch(r'(?:who should i follow[ -]?up with|(?:show|list)(?: me)? follow[ -]?ups) (?:about|for|on) (.+)',q)
    if follow:
        return 'follow',follow[1]
    recipient=re.fullmatch(r'(?:what did i email|did i email|what have i emailed|search (?:my )?emails? to) (.+?) (?:about|for|mentioning) (.+)',q)
    if recipient:
        return 'recipient',recipient.groups()
    speaker=re.fullmatch(r'what did (.+?) (?:say|write|tell me) about (.+)',q)
    if not speaker:
        speaker=re.fullmatch(r'did (.+?) (?:mention|talk about|write about) (.+)',q)
    if speaker:
        if speaker[1]=='i':
            return 'outgoing',speaker[2]
        return 'speaker',speaker.groups()
    patterns=[
        ('mail_original',r'(?:search|find|show)(?: me)?(?: all)?(?: my)?(?: original)? (?:sent mail|(?:sent )?e-?mails?)(?: for| about| mentioning| containing)? (.+)'),
        ('mail',r'who (?:did i email|have i emailed|did i send an email to) (?:about|regarding|mentioning) (.+)'),
        ('original',r'(?:search|find|show)(?: me)?(?: all)?(?: my)?(?: original)? whatsapp(?: messages| chats)?(?: for| about| mentioning)? (.+)'),
        ('incoming',r'who (?:mentioned|brought up|messaged me about) (.+)'),
        ('outgoing',r'who did i (?:tell|message|text) about (.+)'),
        ('advice',r'who (?:has |had )?(?:recommended to me|recommended|suggested|told me about|pointed me (?:to|towards)|shared|sent me)(?: me)? (.+?)(?: with me| to me)?'),
        ('topic',r'who (?:did i|have i) (?:discuss(?:ed)?|talk(?:ed)? (?:to|with) about|chat(?:ted)? (?:to|with) about|(?:speak|spoke) (?:to|with) about|spoken (?:to|with) about) (.+?)(?: with)?'),
        ('topic',r'who (?:mentioned|talked about|discussed|brought up)(?: the topic of)? (.+?)(?: with me)?'),
        ('topic',r'(?:find|search|show)(?: me)? (?:all |my )?(?:conversations|chats|messages|memories) (?:about|on|mentioning|for) (.+)')]
    for mode,pattern in patterns:
        match=re.fullmatch(pattern,q)
        if match:
            return mode,match[1]
    return None


def terms(text):
    text=re.sub(r'(?<=\d),(?=\d)','',text.casefold())
    text=re.sub(r'\bstart[ -]ups?\b','startup',text)
    text=text.replace('artificial intelligence','ai')
    return {word[:-1] if len(word)>3 and word.endswith('s') and not word.endswith(('ss','us','is')) else word
            for word in re.findall(r'[\w+#]+',text) if word not in {'a','an','the','some','any','my','me','about','for','to','of'}}


def matches(query,value):
    words=terms(value)
    if query & {'career','job'}:
        if not words & {'career','job','internship','placement','recruitment','cv','résumé'}:
            return False
        query=query-{'career','job','resource','advice','site','website','board','tool'}
    return query<=words


# Require language attributing advice to the contact, not a suggestion by the owner.
ADVICE=re.compile(r"\bthey\b(?:(?!\b(?:you|not|never|nobody)\b|n['’]t\b|[.!?]).){0,110}?\b(?:suggested|recommended|advised|shared|sent|pointed|introduced|encouraged|proposed|offered)\b",re.I)


def original_hits(db,people,mode,topic,found):
    from . import originals
    phrase=topic.strip('"“”')
    exact=phrase!=topic
    query=terms(phrase)
    if not phrase or (not exact and not query):
        return 'Try a specific word or quoted phrase.'
    seen=set()
    missing=0
    for key,receipt,day,line,sent,body in originals.messages(db,people):
        if key is None:
            missing=receipt
            continue
        if sent and mode in ('incoming','speaker','advice') or not sent and mode=='outgoing':
            continue
        if mode=='advice' and not re.search(r"\b(?:i (?:recommend|suggest)|you (?:could|should) (?:try|check out)|i['’]d recommend|worth checking out)\b",body,re.I):
            continue
        text=' '.join(body.split())
        lower=text.casefold()
        if exact:
            if phrase not in lower:
                continue
        elif not (matches(query,text) if mode=='advice' else query<=terms(text)):
            continue
        identity=key,day,sent,text
        if identity in seen:
            continue
        seen.add(identity)
        pos=lower.find(phrase)
        if pos<0:
            pos=min((lower.find(w) for w in query if w in lower),default=0)
        start=max(0,pos-95)
        snippet=('…' if start else '')+text[start:start+320]+('…' if len(text)>start+320 else '')
        found[key].append(dict(text=snippet,day=day,original=True,
            speaker='You' if sent else people[key]['name'],ref=f'WhatsApp · Chat {receipt} · Line {line}'))
    return (f' {missing} linked archive(s) unavailable. Reimport the original ZIP to restore search.' if missing else '')


def search(db, request):
    if request[0] in ('timeline','emailed','links'):
        from . import temporal_graph
        return temporal_graph.search(db,request)
    mode,topic=request
    people=store.network_profiles(db)
    found=defaultdict(list)
    labels=defaultdict(dict)
    notice=''
    from . import mail_originals
    scope=people
    if mode in ('speaker','recipient'):
        name,topic=topic
        if name.isdecimal() and len(name)<16:
            ids=[int(name)] if int(name) in people else []
        else:
            ids=store.matches(db,name) or store.candidates(db,name)
        if len(ids)==1:
            scope={ids[0]:people[ids[0]]}
        else:
            scope={}
            notice='Which person do you mean? Try their full name.'
    if scope and mode not in ('shared','follow','mail','mail_original','recipient'):
        notice=original_hits(db,scope,mode,topic,found)
    if scope and mode in ('mail','mail_original','topic','outgoing','incoming','recipient','speaker'):
        mail_originals.hits(db,scope,mode,topic,found)
    query=terms(topic)
    if mode=='original':
        topic=topic.strip('"“”')
    if mode in ('topic','advice','follow'):
        for row in db.execute('SELECT * FROM contact_memories ORDER BY day DESC,line DESC,receipt DESC'):
            key=row['contact']
            p=people.get(key)
            if not p:
                continue
            text=row['summary']
            if mode=='follow':
                if topic and (not query or not matches(query,text+' '+(row['question'] or ''))):
                    continue
                if not row['question'] or p['blocked'] or p['held']:
                    continue
            elif not query or not matches(query,text) or (mode=='advice' and not ADVICE.search(text)):
                continue
            if any(hit['text']==text and not hit.get('original') for hit in found[key]):
                continue
            found[key].append(dict(text=text,day=row['day'],ref=f"WhatsApp · Chat {row['receipt']} · Line {row['line']}",
                                   question=row['question'] if mode=='follow' else None))
    if mode in ('shared','topic','advice'):
        refs={}
        for r in db.execute("""SELECT i.contact,t.label,m.kind,e.receipt,e.day,e.line FROM chat_topic_mentions m
                JOIN chat_topics t ON t.id=m.topic JOIN chat_evidence e ON e.id=m.evidence
                JOIN contact_imports i ON i.id=e.receipt WHERE i.state='attached' ORDER BY e.day,e.line"""):
            refs[r['contact'],r['kind'],r['label'].casefold()]=r
        for key,p in people.items():
            if mode=='advice' and query:
                # Use only explicit, attributed sentences in accepted, uncorrected notes.
                names={p['name'],p['name'].split()[0]}
                author='|'.join(re.escape(n) for n in names)
                attribution=re.compile(r'^(?:'+author+r'|they|she|he) (?:recommended|suggested|shared|sent me|advised|pointed me to)\b',re.I)
                for event in p['history']:
                    if event.get('corrections'):
                        continue
                    for sentence in re.split(r'(?<=[.!?])\s+|\n',event['body']):
                        if attribution.match(sentence) and matches(query,sentence):
                            found[key].append(dict(text=sentence,ref=f"Note {event['id']}",day=event['created'][:10]))
            if mode=='advice':
                continue
            for entry in lookup.evidence(p):
                kind,value=entry['kind'],entry['value']
                if kind not in ('discussion','recurring','shared_topic','likes'):
                    continue
                if mode=='topic' and kind=='likes':
                    continue
                if mode!='shared' and (not query or not matches(query,value)):
                    continue
                day=entry['created'][:10]
                ref=lookup.citation(entry)
                source=refs.get((key,kind,value.casefold())) if entry.get('citation')=='import:whatsapp' else None
                if source:
                    day=source['day']
                    ref=f"WhatsApp · Chat {source['receipt']} · Line {source['line']}"
                if mode=='shared':
                    group='Shared interests' if kind=='likes' else 'Common conversation topics'
                    labels[group,value.casefold()].setdefault(key,dict(label=value,day=day,ref=ref))
                elif not any(hit['ref']==ref or (mode=='topic' and matches(query,hit['text'])) for hit in found[key]):
                    prefix='Discussed'
                    found[key].append(dict(text=prefix+' · '+value,day=day,ref=ref))
    if mode in ('topic','mail') and query and not topic.startswith(('"','“')):
        for key,p in people.items():
            for entry in lookup.evidence(p):
                if (entry['kind'] in ('email_context','email_topic') and matches(query,entry['value'])
                        and not any(hit.get('attribution') and hit['day']==entry['created'][:10] for hit in found.get(key,()))):
                    found[key].append(dict(text=entry['value'],day=entry['created'][:10],
                                           ref='Sent mail · '+str(entry['claim'])))
    def person(key):
        p=people[key]
        return dict(id=key,name=p['name'],restricted=bool(p['blocked'] or p['held']),entries=[])
    groups=[]
    if mode=='shared':
        for (category,_),members in sorted(labels.items(),key=lambda pair:(pair[0][0]!='Shared interests',-len(pair[1]),pair[0][1])):
            if len(members)<2:
                continue
            title=next(iter(members.values()))['label']
            groups.append(dict(title=title,category=category,members=[dict(person(k),**hit) for k,hit in members.items()]))
            for k in members:
                found.setdefault(k,[])
    rows=[dict(person(k),hits=sorted(hits,key=lambda h:h['day'],reverse=True)) for k,hits in found.items()]
    rows.sort(key=lambda r:r['hits'][0]['day'] if r['hits'] else '',reverse=True)
    count=len(rows)
    message={
        'mail_original':'Original emails matching “'+topic+'”.',
        'recipient':'Sent emails matching “'+topic+'”.',
        'mail':'Sent emails about “'+topic+'”.',
        'original':'Original WhatsApp messages matching “'+topic+'”.',
        'incoming':'People who mentioned “'+topic+'” in linked conversations.',
        'outgoing':'Your messages about “'+topic+'”.',
        'speaker':'Original messages about “'+topic+'”.',
        'follow':'Suggested questions, starting with the most recent conversations.',
        'advice':'Recommendations related to “'+topic+'”.',
        'topic':'Conversations about “'+topic+'”.',
        'shared':'Recorded interests and conversation topics are grouped separately.' if groups and groups[0]['category']=='Shared interests' else
                 'No shared interests are confirmed. These topics came up with multiple people.'}[mode]
    if not count:
        message={'follow':'No suggested follow-ups are available for contacts you can reach out to.',
                 'shared':'No overlapping interests or discussion topics found.',
                 'advice':'No recorded recommendation matched “'+topic+'”.',
                 'mail':'No linked email matched “'+topic+'”.',
                 'topic':'No linked conversation matched “'+topic+'”.'}.get(mode,'No matching original messages found.')
    if notice:
        message=notice if notice.startswith('Which') else message+' '+notice
    return dict(rows=rows,groups=groups,answer=message,subject=rows[0]['id'] if count==1 else None,
                trace=dict(route='network search',models=[],ids=[r['id'] for r in rows]))
