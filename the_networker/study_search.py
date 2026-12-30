"""Separate dated student evidence from workplace defaults and undated study history."""
from datetime import date
import re
from . import lookup,store,temporal

QUESTION=re.compile(r"who(?: is| are|'s)? (?:currently |still |now )?(?:studying|studies|enrolled|a student|students) at (.+)",re.I)


def school(name):
    return re.sub(r'^(?:the )?university of | university$','',' '.join(name.casefold().split()))


def records(db,profiles,today):
    for key,p in profiles.items():
        for e in lookup.evidence(p):
            if e['kind']!='education':
                continue
            span=next(iter(e.get('periods',[])),None)
            day=e['created'][:10]
            current=e.get('citation','').startswith(('current-study:', 'workcheck:'))
            if span:
                point=today.year*12+today.month
                current=temporal.bounds(span['start'])[1]<=point<=temporal.bounds(span['end'])[0]
                if current:
                    day=today.isoformat()
            reason='Study period includes today' if current and span else 'Recorded as studying' if current else 'Education on file'
            if e.get('position',{}).get('basis')=='directory':
                current=True
                reason='Student label on an institutional address'
            if span:
                reason+=' · '+span['start']+' to '+span['end']
            yield key,e['value'],day,reason,lookup.citation(e).split(' · ')[0],current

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
    noun='contact' if count==1 else 'contacts'
    answer=f'{count} {noun} with student evidence at {org} since September {start[:4]}. Current enrolment may have changed.'
    if not rows:
        answer='No student or education evidence found for '+org+'.'
    return dict(answer=answer,groups=groups,rows=rows,subject=None,
                trace=dict(route='network search',models=[],ids=[r['id'] for r in rows]))
