"""Local, read-only execution. Each matched filter requires its own source witness."""
from collections import defaultdict
from datetime import date
import re
from . import store, originals, study_search, lookup, friendships, affiliations

FACTS = {'education':{'education'}, 'employer':{'employer','former','affiliation'},
         'role':{'role'}, 'interest':{'likes'}, 'skill':{'specialism','offer'}}
CHAT = {'incoming','outgoing','whatsapp','message'}
MAIL = {'email','reply','message'}


LABELS = dict(person='contact',friend='friend of',education='studied at',student='recent student evidence at',
              employer='employer on record',role='role',interest='interest',skill='expertise',
              whatsapp='WhatsApp',incoming='incoming WhatsApp',outgoing='outgoing WhatsApp',
              email='sent email',reply='quoted email reply',message='WhatsApp or email')


def answer(rows, text):
    return dict(answer=text,rows=rows,groups=[],subject=rows[0]['id'] if len(rows)==1 else None,
                trace=dict(route='network search',models=[],ids=[r['id'] for r in rows]))


def excerpt(text,term):
    if not text.strip():
        return
    match = re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text,re.I) if term else None
    if term and not match:
        return
    start = max(0,match.start()-85) if match else 0
    return ('…' if start else '')+text[start:start+320]+('…' if len(text)>start+320 else '')


def search(db,plan):
    if not plan:
        return answer([], 'I couldn’t verify every filter. Try naming the person, school or topic and each channel explicitly.')
    db.execute('SAVEPOINT verified_search')
    try:
        return execute(db,plan)
    finally:
        db.execute('RELEASE verified_search')


def execute(db,plan):
    people,citations,links = store.network_profiles(db,include_edges=True)
    found = defaultdict(dict)
    missing = 0

    def record(key,condition,day,text,ref,label=''):
        if key not in people or not text:
            return
        prior = found[key].get(condition)
        if not prior or prior['day']<day:
            found[key][condition] = dict(day=day,text=text,ref=ref,original=bool(label),attribution=label)

    # A title at an employer needs a single position witness. Independent
    # person-level intersections would attach a former title to every company.
    bound = set()
    employers = [f for f in plan.filters if f[0]=='employer']
    titles = [f for f in plan.filters if f[0]=='role']
    if plan.join=='all' and employers and titles:
        bound.update(employers+titles)
        for key,p in people.items():
            for fact in lookup.evidence(p):
                pos = fact.get('position')
                if not pos or fact['kind'] not in FACTS['employer'] or not pos['title']:
                    continue
                if not all(excerpt(pos['name'],t) or excerpt(fact['value'],t) for _,t in employers):
                    continue
                if not all(excerpt(affiliations.role_key(pos['title']),affiliations.role_key(t)) for _,t in titles):
                    continue
                eid = citations.get(('claims',fact['claim']))
                if eid:
                    ref = lookup.citation(fact)+f' · E{eid}'
                    for clause in bound:
                        value = pos['name'] if clause[0]=='employer' else pos['title']
                        record(key,clause,fact['created'][:10],LABELS[clause[0]]+' · '+value,ref)
    for condition in plan.filters:
        if condition in bound:
            continue
        kind,term = condition
        if kind in ('person','friend'):
            ids = ([int(term[1:])] if term.startswith('#') and term[1:].isdigit() and int(term[1:]) in people
                   else store.matches(db,term) or store.candidates(db,term))
            if len(ids)!=1:
                return answer([],f'Please give a unique full name for “{term}”.')
            target = ids[0]
            name = people[target]['name']
            if kind=='person':
                record(target,condition,'',name,f'Contact #{target}')
            else:
                for a,b,w,stamp,eid in links:
                    if target in (a,b) and w>=2:
                        record(b if target==a else a,condition,stamp[:10],
                               friendships.LEVELS[w-1]+' with '+name,f'Confirmed link · E{eid}')
        elif kind=='student':
            today = date.today()
            start = f'{today.year-(today.month<9)}-09-01'
            for key,name,day,reason,ref,current in study_search.records(db,people,today):
                if current and start<=day<=today.isoformat() and study_search.school(term)==study_search.school(name):
                    record(key,condition,day,reason+' · '+name,ref)
        elif kind in FACTS:
            for key,p in people.items():
                for fact in lookup.evidence(p):
                    if fact['kind'] not in FACTS[kind] or fact.get('citation')=='import:durham-default':
                        continue
                    value = fact['value']
                    if kind=='education':
                        if study_search.school(value)!=study_search.school(term):
                            continue
                    elif kind=='role':
                        if not excerpt(affiliations.role_key(value),affiliations.role_key(term)):
                            continue
                    elif not excerpt(value,term) and not excerpt(fact.get('position',{}).get('name',''),term):
                        continue
                    source = ('claims',fact['claim']) if fact.get('claim') else ('notes',fact['note'])
                    eid = citations.get(source)
                    if eid:
                        record(key,condition,fact['created'][:10],lookup.LABELS[fact['kind']]+' · '+value,
                               lookup.citation(fact)+f' · E{eid}')

    graph = {f for f in plan.filters if f[0] not in CHAT|MAIL}
    scope = {k for k in people if plan.join=='any' or graph<=found.get(k,{}).keys()}
    chats = [f for f in plan.filters if f[0] in CHAT]
    mails = [f for f in plan.filters if f[0] in MAIL]
    if chats and scope:
        for key,receipt,day,line,sent,body in originals.messages(db,scope):
            if key is None:
                missing = receipt
                continue
            if not day.startswith(plan.period):
                continue
            for clause in chats:
                kind,term = clause
                if (sent and kind=='incoming') or (not sent and kind=='outgoing'):
                    continue
                record(key,clause,day,excerpt(body,term),f'WhatsApp · Chat {receipt} · Line {line}',
                       ('You' if sent else people[key]['name'])+' wrote')
    if mails and scope:
        for row in db.execute("""SELECT i.contact,m.day,m.subject,m.sent,m.reply,m.is_group,v.id
                FROM mail_messages m JOIN mail_recipients l ON l.message=m.digest
                JOIN contact_imports i ON i.id=l.receipt JOIN current_evidence v
                ON v.origin='mail_messages' AND v.locator=json_array(m.digest)
                WHERE i.source='sent-mail' AND i.state='attached'"""):
            key = row['contact']
            if key not in scope or not row['day'].startswith(plan.period):
                continue
            for clause in mails:
                kind,term = clause
                fields = ['sent','subject'] if kind!='reply' else []
                if kind!='email' and not row['is_group'] and not plan.period:
                    fields.append('reply')
                for field in fields:
                    snippet = excerpt(row[field],term)
                    if snippet:
                        label = {'sent':'You wrote','reply':'Quoted reply from '+people[key]['name'],
                                 'subject':'Subject'}[field]
                        channel = 'Group email' if row['is_group'] else 'Sent mail'
                        record(key,clause,row['day'],snippet,f"{channel} · E{row['id']} · {row['subject'][:100]}",label)
                        break

    rows = []
    for key in sorted(found,key=lambda k:people[k]['name'].casefold()):
        hits = [found[key][f] for f in plan.filters if f in found[key]]
        if hits and (plan.join=='any' or len(hits)==len(plan.filters)):
            p = people[key]
            rows.append(dict(id=key,name=p['name'],restricted=bool(p['blocked'] or p['held']),hits=hits))
    criteria = (' and ' if plan.join=='all' else ' or ').join(
        LABELS[kind]+(' “'+term+'”' if term else '') for kind,term in plan.filters)
    count = len(rows)
    text = (f"{count} contact{'s' if count!=1 else ''} matched " if count else 'No linked evidence matched ')+criteria+'.'
    if plan.period:
        text += ' Message dates in '+plan.period+'.'
    if missing:
        text += f' Partial search. {missing} WhatsApp archives unavailable.'
    if any(k=='student' for k,_ in plan.filters):
        text += ' Student evidence is from this academic year. Enrolment may have changed.'
    return answer(rows,text)
