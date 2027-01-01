"""Optional archive context. Join only one-to-one threads to unique profile URLs."""
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import io
import json
import re
import zipfile

from . import enrichment, identity, whatsapp


def profile(value):
    m=re.fullmatch(r'https://(?:www\.)?linkedin\.com/in/([^/?#\s,]+)/?',value.strip(),re.I)
    return m[1].casefold() if m else None


def read(z,name):
    matches=[e for e in z.infolist() if e.filename.split('/')[-1].lower()==name]
    if len(matches)!=1 or matches[0].file_size>32*1024*1024:
        raise ValueError('Use a LinkedIn ZIP containing one '+name+' under 32 MiB')
    return csv.DictReader(io.StringIO(z.read(matches[0]).decode('utf-8-sig')))


def collect(db,z):
    people=defaultdict(set)
    for r in db.execute("""SELECT contact,value FROM claims JOIN active_contacts ON contact=active_contacts.id
        WHERE kind='website' AND state='accepted'"""):
        people[profile(r['value'])].add(r['contact'])
    invitations=[]
    owners=set()
    for row in read(z,'invitations.csv'):
        if row['Direction'] not in ('INCOMING','OUTGOING'):
            continue
        incoming=row['Direction']=='INCOMING'
        left,right=profile(row['inviterProfileUrl']),profile(row['inviteeProfileUrl'])
        owner,other=(right,left) if incoming else (left,right)
        if owner:
            owners.add(owner)
        if other and len(people[other])==1:
            invitations.append((next(iter(people[other])),incoming,row['Sent At']))
    if len(owners)!=1:
        raise ValueError('Cannot identify a single archive owner from invitations.')
    owner=owners.pop()
    facts={}
    for key,incoming,stamp in invitations:
        day=datetime.strptime(stamp,'%m/%d/%y, %I:%M %p').date().isoformat()
        facts[key,'invitation','Received' if incoming else 'Sent']=day
    threads=defaultdict(list)
    for row in read(z,'messages.csv'):
        if row['CONVERSATION ID']:
            threads[row['CONVERSATION ID']].append(row)
    patterns={**whatsapp.TOPICS,'School':r'school|gcse|sixth form|a-levels?',
              'Computer science':r'computer science','Business':r'business|startups?',
              'German':r'german','Physics':r'physics','Research':r'research',
              'Hackathons':r'hackathon|hacktheburgh','Technology':r'technology'}
    for rows in threads.values():
        parties={profile(r[k]) for r in rows for k in ('SENDER PROFILE URL','RECIPIENT PROFILE URLS')}
        if None in parties or len(parties)!=2 or owner not in parties:
            continue
        other=next(iter(parties-{owner}))
        if len(people[other])!=1:
            continue
        key=next(iter(people[other]))
        messages=[]
        for r in rows:
            text=re.sub(r'<[^>]*>|https?://\S+',' ',r['CONTENT']).strip()
            if not text:
                continue
            day=datetime.strptime(r['DATE'],'%Y-%m-%d %H:%M:%S UTC').date().isoformat()
            messages.append((day,profile(r['SENDER PROFILE URL']),text))
        if {m[1] for m in messages}!={owner,other}:
            continue
        speakers=defaultdict(set)
        for day,sender,text in messages:
            def remember(kind,label):
                k=(key,kind,label)
                facts[k]=max(day,facts.get(k,''))
            remember('exchange','LinkedIn')
            for label,pattern in patterns.items():
                if re.search(r'\b(?:'+pattern+r')\b',text,re.I):
                    remember('discussion',label)
                    speakers[day,label].add(sender)
                    if len(speakers[day,label])==2:
                        remember("shared_topic",label)
    return facts


def ingest(db,raw,token=None):
    with db:
        db.execute('BEGIN IMMEDIATE')
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                facts=collect(db,z)
        except (zipfile.BadZipFile,KeyError,csv.Error,TypeError,RuntimeError) as exc:
            raise ValueError('Expected a complete LinkedIn archive with invitations and messages.') from exc
        digest=hashlib.sha256(raw+json.dumps(sorted(facts.items())).encode()).hexdigest()
        if token and token!=digest:
            raise ValueError('The matches changed. Preview the archive again.')
        counts=Counter()
        for (key,kind,value),day in facts.items():
            cur=db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
                VALUES(?,?,?,?,'import:linkedin:context',?,'accepted',?,CURRENT_TIMESTAMP)
                ON CONFLICT(contact,kind,value,source) DO UPDATE SET created=excluded.created
                WHERE claims.state='accepted' AND claims.created<excluded.created""",
                (key,kind,value,'LinkedIn · '+value,enrichment.revision(db,key),day))
            counts[kind if cur.rowcount else 'repeated']+=1
            if cur.rowcount:
                identity.invalidate(db,(key,key))
        if not token:
            db.rollback()
        return dict(counts=dict(counts),confirmation=digest,awaiting_review=0)
