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


def revisions(db):
    """Use version identifiers in the stamp without disclosing private evidence in the list."""
    versions=defaultdict(list)
    for key,eid in db.execute("""SELECT payload->>'contact',id FROM current_evidence
              WHERE origin IN ('claims','notes','contact_imports','images')
            UNION ALL SELECT payload->>'target',id FROM current_evidence WHERE origin='claim_targets'
            UNION ALL SELECT payload->>'a',id FROM current_evidence WHERE origin IN ('pair_status','friendships')
            UNION ALL SELECT payload->>'b',id FROM current_evidence WHERE origin IN ('pair_status','friendships')
            UNION ALL SELECT m.contact,v.id FROM event_members m JOIN current_evidence v
              ON v.locator=json_array(m.event) AND v.origin IN ('shared_events','photo_events')
            UNION ALL SELECT n.contact,v.id FROM notes n JOIN current_evidence v
              ON v.payload->>'note'=n.id AND v.origin IN ('corrections','reviews')
            UNION ALL SELECT i.contact,v.id FROM contact_imports i JOIN current_evidence v
              ON v.payload->>'receipt'=i.id AND v.origin IN ('chat_evidence','chat_recaps','import_photo_links')
            ORDER BY 2"""):
        versions[key].append(eid)
    return versions


def scan(db):
    versions=revisions(db)
    fields=defaultdict(lambda:defaultdict(list))
    for key,kind,value in db.execute("""SELECT contact,kind,value FROM claims WHERE state='accepted'
            AND kind IN ('email','phone','website','affiliation','education','connected_on') ORDER BY id"""):
        fields[key][kind].append(value)
    sources=defaultdict(set)
    for key,source in db.execute("SELECT contact,source FROM contact_imports WHERE state='attached'"):
        sources[key].add(source)
    linked={key for pair in db.execute("""SELECT a,b FROM active_friendships UNION SELECT a,b FROM pair_status
            UNION SELECT c.contact,t.target FROM claim_targets t JOIN claims c ON t.claim=c.id
              WHERE c.state='accepted'""") for key in pair}
    memories={r[0] for r in db.execute('SELECT DISTINCT contact FROM event_members')}
    details={r[0] for r in db.execute("""SELECT DISTINCT contact FROM claims WHERE state='accepted'
        AND kind NOT IN ('email','phone','website','affiliation','education','connected_on')""")}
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
            context.append('Saved connection')
        if key in memories:
            context.append('Shared memories or media')
        if key in details:
            context.append('Other saved profile details')
        if key in notes:
            context.append('Saved notes')
        if values['connected_on']:
            context.append('LinkedIn connection')
        if values['education']:
            context.append('Education recorded')
        item=dict(id=key,name=name,reasons=why,context=context,sources=sorted(sources[key]),
                  details=[v for kind in ('phone','email','website','affiliation') for v in values[kind]])
        stamp=hashlib.sha256(json.dumps([item,versions[key]],sort_keys=True).encode()).hexdigest()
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
