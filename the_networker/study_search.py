"""Separate dated student evidence from workplace defaults and undated study history."""
from datetime import date
import re
from . import lookup,store,temporal

QUESTION=re.compile(r"who(?: is| are|'s)? (?:currently |still |now )?(?:studying|studies|enrolled|a student|students) at (.+)",re.I)


def school(name):
    return re.sub(r'^(?:the )?university of | university$','',' '.join(name.casefold().split()))


def records(db,profiles,today):
    active={}
    for key,p in profiles.items():
        evidence=list(lookup.evidence(p))
        sources={e['citation'] for e in evidence if e['kind']=='role' and e['value'].casefold()=='student' and e.get('citation')}
        addresses={e['value'].casefold() for e in evidence if e['kind']=='email'}
        active[key]=(sources,addresses)
        for e in evidence:
            if e['kind']!='education':
                continue
            span=next(iter(e.get('periods',[])),None)
            day=e['created'][:10]
            current=e.get('citation','').startswith('current-study:')
            if span:
                point=today.year*12+today.month
                current=temporal.bounds(span['start'])[1]<=point<=temporal.bounds(span['end'])[0]
                if current:
                    day=today.isoformat()
            reason='Study period includes today' if current and span else 'Recorded as studying' if current else 'Education on file'
            if span:
                reason+=' · '+span['start']+' to '+span['end']
            yield key,e['value'],day,reason,lookup.citation(e).split(' · ')[0],current
    # Use the latest label on the specific university address. A default employer
    # or an address by itself says nothing about whether someone is a student.
    for row in db.execute("""SELECT i.contact,i.id,json_extract(i.data,'$.facts[0][1]') AS address,
          m.key AS digest,json_extract(m.value,'$.day') AS day
          FROM contact_imports i,json_each(i.data,'$.mail') m,json_each(m.value,'$.roles') role
          WHERE i.source='sent-mail' AND i.state='attached'
          AND json_extract(role.value,'$[0]')='directory' AND json_extract(role.value,'$[1]')='Student'"""):
        key=row['contact']
        if key not in active or not row['address'] or not row['address'].lower().endswith('@durham.ac.uk'):
            continue
        sources,addresses=active[key]
        if row['address'].lower() not in addresses:
            continue
        if 'import:sent-mail:directory:'+row['digest'] in sources:
            yield key,'Durham University',row['day'],'Student label on a Durham address','Sent mail · record '+str(row['id']),True


def search(db,org,today=None):
    today=today or date.today()
    start=f'{today.year-(today.month<9)}-09-01'
    profiles=store.network_profiles(db)
    best={}
    for key,name,day,reason,ref,dated in records(db,profiles,today):
        if school(name)!=school(org):
            continue
        tier=0 if dated and start<=day<=today.isoformat() else 1
        if key in best and (tier>best[key][0] or (tier==best[key][0] and day<=best[key][1]['day'])):
            continue
        best[key]=(tier,dict(day=day,ref=ref,text=reason+' · '+name))
    rows=[]
    groups=[]
    for tier,title in enumerate(('Student evidence this academic year','Older or undated education · current status unknown')):
        members=[]
        for key in sorted(best,key=lambda k:profiles[k]['name'].casefold()):
            rank,hit=best[key]
            if rank!=tier:
                continue
            p=profiles[key]
            person=dict(id=key,name=p['name'],restricted=bool(p['blocked'] or p['held']),entries=[])
            rows.append(dict(person,hits=[hit]))
            members.append(dict(person,**hit))
        if members:
            groups.append(dict(category='',title=title,members=members))
    count=sum(rank==0 for rank,_ in best.values())
    answer=f'{count} contacts with student evidence at {org} since September {start[:4]}. Current enrolment may have changed.'
    if not rows:
        answer='No student or education evidence found for '+org+'.'
    return dict(answer=answer,groups=groups,rows=rows,subject=None,
                trace=dict(route='network search',models=[],ids=[r['id'] for r in rows]))
