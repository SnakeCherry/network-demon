"""Rebuild private suggestions from accepted evidence, without mutating facts."""
from collections import defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
import json

from . import graph, lookup, store, temporal

GROUP = {'affiliation':'company','employer':'company','former':'company',
         'education':'education','specialism':'expertise'}
GAPS = [('relationship',{'relationship','met'},'Where or how did you meet?'),
        ('expertise',{'specialism'},'What do they specialise in?'),
        ('interests',{'likes','dislikes','past_interest'},'What do they enjoy?'),
        ('work',{'employer','affiliation'},'Where do they work now?')]
PRIORITY = {'conflict':0,'check':1,'age':2,'gap':3}


def reference(e):
    return dict(source=lookup.citation(e), recorded=e['created'][:10],
                kind=e['kind'], value=e['value'])


def review(profile,today,hidden):
    items = list(lookup.evidence(profile))
    kinds = {e['kind'] for e in items}
    suggestions = []
    def add(reason,field,question,entries):
        refs = sorted((reference(e) for e in entries),key=lambda r:(r['recorded'],r['source']))
        key = sha256(json.dumps([reason,field,refs],sort_keys=True).encode()).hexdigest()
        if (profile['id'],key) not in hidden:
            suggestions.append(dict(reason=reason,field=field,question=question,
                                    evidence=refs,fingerprint=key))

    by_subject = defaultdict(list)
    for e in lookup.recorded(profile):
        if e['kind'] in ('likes','dislikes','past_interest'):
            by_subject[graph.normal(e['value'])].append(e)
    for topic,entries in by_subject.items():
        if any(e['kind']=='likes' for e in entries) and any(e['kind']!='likes' for e in entries):
            add('conflict','interests',f'Is {topic} still an interest?',entries)

    jobs = [e for e in items if e['kind'] in ('employer','affiliation')]
    if len({graph.normal(e['value']) for e in jobs})>1:
        add('check','work','Which employers are current? Multiple roles are possible.',jobs)
    for field,entries in [('work',jobs),('interests',[e for e in items if e['kind']=='likes'])]:
        groups = defaultdict(list)
        for e in entries:
            groups[graph.normal(e['value'])].append(e)
        for values in groups.values():
            latest = max(date.fromisoformat(e['created'][:10]) for e in values)
            if (today-latest).days>=365:
                add('age',field,f"Still accurate? {values[0]['value']} was last recorded on {latest}.",values)
    for field,required,question in GAPS:
        if not kinds & required:
            add('gap',field,question,[])
    return sorted(suggestions,key=lambda s:PRIORITY[s['reason']])


def history(profile):
    changes = []
    for event in sorted(profile['history'],key=lambda e:(e['created'],e['id'])):
        facts = [(o['kind'],o['value']) for o in event['observations']
                 if o['kind'] in ('relationship','met','specialism','likes','past_interest','dislikes','role','offer')]
        facts += [(k,event['facts'][k]) for k in ('employer','former') if event['facts'].get(k)]
        if facts:
            changes.append(dict(day=event['created'][:10],note=event['id'],facts=facts))
    return changes


def connections(profiles,key,limit=10):
    def contexts(person):
        result = defaultdict(list)
        for item in lookup.evidence(person):
            if item['kind'] in GROUP:
                result[GROUP[item['kind']],graph.normal(item['value'])].append(item)
        return result

    own = contexts(profiles[key])
    candidates = []
    for other,p in profiles.items():
        if other==key or p['held'] or p['blocked']:
            continue
        theirs = contexts(p)
        shared = []
        for group,topic in sorted(own.keys() & theirs.keys()):
            left,right = own[group,topic],theirs[group,topic]
            timing = temporal.compare(left,right)[2] if group!='expertise' else None
            shared.append(dict(group=group,value=left[0]['value'],timing=timing,
                               sources=[lookup.citation(e) for e in left+right]))
        if shared:
            candidates.append(dict(id=other,name=p['name'],shared=shared))
    def order(row):
        active = [s for s in row['shared'] if s['timing']!='separate']
        return (-sum(s['timing']=='overlap' for s in active),-len(active),row['id'])
    return sorted(candidates,key=order)[:limit]


def report(db,key=None,today=None):
    today = today or datetime.now(timezone.utc).date()
    profiles = store.network_profiles(db)
    hidden = {tuple(row) for row in db.execute('SELECT contact,fingerprint FROM profile_dismissals')}
    if key is not None and key not in profiles:
        raise ValueError('Choose an active contact ID')
    rows = []
    for p in ([profiles[key]] if key is not None else profiles.values()):
        restricted = bool(p['blocked'] or p['held'])
        suggestions = [] if restricted else review(p,today,hidden)
        if not suggestions and key is None:
            continue
        row = dict(id=p['id'],name=p['name'],suggestions=suggestions)
        if key is not None:
            row.update(history=history(p),restricted=restricted,
                       facts=[reference(e) for e in lookup.evidence(p)
                              if e['kind'] not in ('phone','email','website','contact_note')],
                       connections=[] if restricted else connections(profiles,key))
        rows.append(row)
    return sorted(rows,key=lambda r:(PRIORITY[r['suggestions'][0]['reason']] if r['suggestions'] else 4,r['id']))


def dismiss(db,key,fingerprint):
    with db:
        db.execute('BEGIN IMMEDIATE')
        item = report(db,key)[0]
        if not any(s['fingerprint']==fingerprint for s in item['suggestions']):
            raise ValueError('Suggestion changed. Review the latest evidence.')
        db.execute('INSERT INTO profile_dismissals(contact,fingerprint) VALUES (?,?)',(key,fingerprint))


def fill(db,key,fingerprint,value):
    """Save one explicitly verified missing field without creating an encounter."""
    from . import identity, enrichment
    if not isinstance(value,str) or not 1<=len(value.strip())<=240 or not value.isprintable():
        raise ValueError('Enter a single detail up to 240 characters.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        profile = report(db,key)[0]
        gap = next((s for s in profile['suggestions'] if s['reason']=='gap'
                    and s['fingerprint']==fingerprint),None)
        if not gap:
            raise ValueError('This profile changed. Check it again.')
        kind = {'relationship':'met','work':'employer','expertise':'specialism','interests':'likes'}[gap['field']]
        value = value.strip()
        change = db.execute("""INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp,state,decided)
            VALUES (?,?,?,?,'profile review',?,'accepted',CURRENT_TIMESTAMP)""",
            (key,kind,value,value,enrichment.revision(db,key)))
        if not change.rowcount:
            raise ValueError('This value was previously reviewed. Check the claim history.')
        identity.invalidate(db,(key,key))


def detail(db,key,item):
    import re
    value=item.get('value')
    if not isinstance(value,str) or not value.strip() or len(value)>240:
        raise ValueError('Enter a detail up to 240 characters.')
    value=value.strip()
    current=bool(re.match(r'(?:studies|is (?:currently )?studying) at ',value,re.I))
    kind='role' if re.match(r'(runs|leads|heads)\s+.',value,re.I) else 'detail'
    for pattern,label in [(r'(?:likes|loves|enjoys|is interested in)','likes'),
                          (r'(?:studies|studied|is (?:currently )?studying) at','education'),(r'works at','employer'),
                          (r'we met at','met'),(r'we discussed','discussion'),
                          (r'is an?','role')]:
        match=re.fullmatch(pattern+r'\s+(.+)',value,re.I)
        if match:
            kind,value=label,match[1].strip().removesuffix('.')
            break
    return remember(db,key,dict(person=item.get('person'),kind=kind,value=value),quick=True,current=current)


def remember(db,key,item,*,quick=False,current=False):
    """One approved observation from the profile. Never creates an outreach task."""
    from . import identity,enrichment
    kind=item.get('kind')
    value=item.get('value')
    if not quick and kind not in ('met','specialism','discussion','former','likes','education','connection'):
        raise ValueError('Select a supported detail.')
    if not isinstance(value,str) or not 1<=len(value.strip())<=240 or not value.isprintable():
        raise ValueError('Add one short detail.')
    value=value.strip()
    day=date.fromisoformat(item.get('day') or date.today().isoformat())
    if day>date.today():
        raise ValueError('Choose today or an earlier day.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if store.contact(db,key)['name']!=item.get('person'):
            raise ValueError('Reopen this profile before saving.')
        if kind=='connection':
            matches=list(db.execute('SELECT id,name FROM active_contacts WHERE name=? COLLATE NOCASE',(value,)))
            if len(matches)!=1 or matches[0]['id']==key:
                raise ValueError('Choose a different person with a unique full name.')
            value=matches[0]['name']
        change=db.execute("""INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
          VALUES(?,?,?,?,?,?,'accepted',?,CURRENT_TIMESTAMP)""",
          (key,kind,value,value,('current-study:' if current else 'profile detail ')+day.isoformat(),enrichment.revision(db,key),day.isoformat()))
        if change.rowcount:
            if kind in ("education","met"):
                from . import workplace
                workplace.durham_default(db,key)
            identity.invalidate(db,(key,key))
        else:
            raise ValueError('This detail was already recorded or withdrawn for that date.')
    return dict(saved=True)
