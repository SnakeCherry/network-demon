"""Explainable, local suggestions. Only an explicit review can move contacts."""
from collections import defaultdict
import hashlib
import json
import re
from . import identity

BRANDS={'apple','microsoft','google','amazon','samsung','dell','three','vodafone','ee','o2',
        'tesco','deliveroo','uber','netflix','spotify','paypal','whatsapp','linkedin','macos',
        'icloud','gmail','outlook','facebook','instagram','openai','discord'}
SERVICE=re.compile(r'\b(?:help\s?desk|reception|switchboard|customer (?:service|support|care)s?|'
                   r'tech(?:nical)? support|fraud (?:line|team)|scam awareness|helpline|hotline|'
                   r'canteen|pharmacy|dental practice|medical centre|taxi service|booking office|'
                   r'admissions office|front desk|voicemail|delivery service)\b')
ORG=re.compile(r'\b(?:limited|ltd|plc|llc|inc|gmbh|corporation|banking|supermarket|restaurant|'
               r'hospital|hotel|airlines|logistics|insurance|council|library|society|sports club)\.?$')
ADDRESS=re.compile(r'^\d+[a-z]?(?:\s*[-–—]\s*\d+)?\s+.+\s(?:road|rd|street|st|avenue|ave|lane|close|drive|way|square)\.?$')
MAILBOX=re.compile(r'^(?:info|contact|support|sales|admin|help|office|enquiries|reception|bookings|team|customerservice)$')


def reasons(name,fields):
    label=' '.join(name.casefold().split())
    base=re.sub(r'\s*\([^()]*\)$','',label).strip()
    reasons=[]
    if ADDRESS.fullmatch(label):
        reasons.append('Looks like a street address')
    if base in BRANDS:
        reasons.append('Matches a company, product or service name')
    if SERVICE.search(base) or base in {'home','gp','work','emergency services','police','dentist','doctor','landline'}:
        reasons.append('Looks like a place, service or shared phone line')
    if ORG.search(base):
        reasons.append('Name ends with an organisation or venue term')
    for email in fields['email']:
        mailbox=email.casefold().partition('@')[0]
        if re.search(r'(?:^|[._-])(?:no[._-]?reply|do[._-]?not[._-]?reply|notifications?)(?:$|[._-])',mailbox):
            reasons.append('Automated sender address')
        elif MAILBOX.fullmatch(mailbox):
            reasons.append('Shared mailbox address')
    return list(dict.fromkeys(reasons))


def scan(db):
    fields=defaultdict(lambda:defaultdict(list))
    for key,kind,value in db.execute("""SELECT contact,kind,value FROM claims WHERE state='accepted'
            AND kind IN ('email','phone','website','affiliation','education','connected_on') ORDER BY id"""):
        fields[key][kind].append(value)
    sources=defaultdict(set)
    for key,source in db.execute("SELECT contact,source FROM contact_imports WHERE state='attached'"):
        sources[key].add(source)
    linked={key for pair in db.execute('SELECT a,b FROM active_friendships') for key in pair}
    notes={r[0] for r in db.execute('SELECT DISTINCT contact FROM notes')}
    kept=dict(db.execute('SELECT contact,fingerprint FROM cleanup_kept'))
    rows=[]
    for key,name in db.execute('SELECT id,name FROM active_contacts ORDER BY name COLLATE NOCASE,id'):
        values=fields[key]
        why=reasons(name,values)
        if not why:
            continue
        context=[]
        if 'whatsapp' in sources[key]:
            context.append('Linked WhatsApp chat')
        if key in linked:
            context.append('Recorded friendship')
        if key in notes:
            context.append('Saved notes')
        if values['connected_on']:
            context.append('LinkedIn connection')
        if values['education']:
            context.append('Education recorded')
        item=dict(id=key,name=name,reasons=why,context=context,sources=sorted(sources[key]),
                  details=[v for kind in ('phone','email','website','affiliation') for v in values[kind]])
        stamp=hashlib.sha256(json.dumps(item,sort_keys=True).encode()).hexdigest()
        if kept.get(key)!=stamp:
            rows.append(dict(item,stamp=stamp))
    return sorted(rows,key=lambda row:bool(row['context']))


def decide(db,action,selected):
    if not isinstance(selected,list) or not selected or any(
        not isinstance(x,dict) or type(x.get('id'))!=int or not isinstance(x.get('stamp'),str)
        for x in selected):
        raise ValueError('Select contacts to review.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        current={r['id']:r['stamp'] for r in scan(db)}
        choices={x['id']:x['stamp'] for x in selected}
        if len(choices)!=len(selected) or any(current.get(k)!=v for k,v in choices.items()):
            raise ValueError('A selected contact changed. Refresh the list and review it again.')
        if action=='cleanup-keep':
            db.executemany('INSERT OR REPLACE INTO cleanup_kept VALUES (?,?)',choices.items())
        elif action=='cleanup-delete':
            for key in choices:
                identity.invalidate(db,(key,key))
                db.execute('INSERT INTO deleted_contacts(contact) VALUES (?)',(key,))
        else:
            raise ValueError('Unknown cleanup action.')
    return dict(count=len(choices))
