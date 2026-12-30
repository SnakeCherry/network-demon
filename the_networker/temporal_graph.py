"""Evidence-backed edges. Only the filtered projection is suitable for answers."""
from collections import defaultdict
import json
from . import store, friendships

# Keep the version interval even when the real-world validity is unknown.
SCHEMA = """
CREATE VIEW temporal_edges AS
SELECT id AS evidence_id, recorded_at, retired_at, baseline,
       payload->>'contact' AS person, payload->>'kind' AS predicate,
       payload->>'value' AS target, payload->>'source' AS source,
       payload->>'created' AS observed_at, NULL AS weight
FROM evidence_versions WHERE origin='claims' AND payload->>'state'='accepted'
UNION ALL
SELECT id, recorded_at, retired_at, baseline, payload->>'a', 'friendship',
       payload->>'b', 'manual', payload->>'updated', payload->>'weight'
FROM evidence_versions WHERE origin='friendships'
"""


def snapshot(db, cutoff=None):
    """Replay visibility, identity decisions and reviewed evidence at a UTC boundary."""
    where = 'retired_at IS NULL'
    args = ()
    if cutoff:
        where = 'recorded_at < ? AND (retired_at IS NULL OR retired_at >= ?)'
        args = (cutoff,cutoff)
    records = defaultdict(dict)
    for row in db.execute(f"""SELECT id,origin,locator,CASE origin
            WHEN 'mail_messages' THEN json_object('subject',payload->>'subject','day',payload->>'day')
            WHEN 'contact_imports' THEN json_object('contact',payload->>'contact','state',payload->>'state')
            ELSE payload END AS payload FROM evidence_versions
            WHERE {where} AND origin IN ('contacts','merges','deleted_contacts',
            'notes','reviews','corrections','contact_imports','mail_messages',
            'mail_recipients','chat_evidence','chat_memories','pair_status') ORDER BY id""",args):
        records[row['origin']][tuple(json.loads(row['locator']))] = (row['id'],json.loads(row['payload']))
    active = {r['id'] for r in db.execute('SELECT id FROM active_contacts')}
    names = {i:p['name'] for (i,),(_,p) in records['contacts'].items()
             if i in active and (i,) not in records['merges'] and (i,) not in records['deleted_contacts']}
    edges = defaultdict(list)

    def add(person,kind,value,date,source,refs,**extra):
        if person in names:
            edges[person].append(dict(kind=kind,value=value,day=(date or '')[:10],
                                      source=source,evidence=refs,**extra))

    for row in db.execute('SELECT * FROM temporal_edges WHERE '+where,args):
        a,b = row['person'],row['target']
        if row['weight']:
            if a in names and b in names:
                for left,right in ((a,b),(b,a)):
                    add(left,friendships.LEVELS[row['weight']-1],names[right],row['observed_at'],
                        'Manual link',[row['evidence_id']],target=right,weight=row['weight'])
        else:
            source = row['source']
            if source=='import:durham-default':
                continue  # A retired automatic default never verified employment.
            add(a,row['predicate'],b,row['observed_at'],source,[row['evidence_id']])

    for (a,b,kind),(eid,status) in records['pair_status'].items():
        if a in names and b in names:
            for left,right in ((a,b),(b,a)):
                add(left,status['label'],names[right],status['updated'],'Status recorded by you',[eid],target=right)

    links = {i:(eid,r['contact']) for (i,),(eid,r) in records['contact_imports'].items()
             if r['state']=='attached' and r['contact'] in names}
    for (receipt,digest),(eid,_) in records['mail_recipients'].items():
        if receipt in links and (digest,) in records['mail_messages']:
            rid,person = links[receipt]
            mid,msg = records['mail_messages'][digest,]
            add(person,'Email',msg['subject'] or '(no subject)',msg['day'],'Sent mail',[mid,eid,rid])
    for eid,m in records['chat_memories'].values():
        event = records['chat_evidence'].get((m['evidence'],))
        if event and event[1]['receipt'] in links:
            cid,c = event
            rid,person = links[c['receipt']]
            add(person,'Conversation',m['summary'],c['day'],f"WhatsApp line {c['line']}",[eid,cid,rid])

    changes = defaultdict(list)
    for eid,c in records['corrections'].values():
        changes[c['note']].append((eid,c))
    for (i,),(eid,note) in records['notes'].items():
        person = note['contact']
        rid,review = records['reviews'].get((i,),(None,{}))
        if person not in names or review.get('state')!='accepted':
            continue
        edits = sorted(changes[i],key=lambda pair:pair[1]['id'])
        event = store._encounter(dict(note,data=review['data']),dict(name=names[person]),[c for _,c in edits])
        refs = [eid,rid]+[key for key,_ in edits]
        for period in event['periods']:
            add(person,period['kind'],period['value'],note['created'],'Reviewed note',refs,
                valid_from=period['start'],valid_to=period['end'])
        for kind,value in event['facts'].items():
            if isinstance(value,str) and not any(p['kind']==kind for p in event['periods']):
                add(person,kind,value,note['created'],'Reviewed note',refs)
        for item in event['observations']:
            add(person,item['kind'],item['value'],note['created'],'Reviewed note',refs)
    return names,edges


def search(db, request):
    # All joins must see the same committed version, including the privacy filter.
    db.execute('SAVEPOINT graph_read')
    try:
        return _search(db,request)
    finally:
        db.execute('RELEASE graph_read')


def _search(db, request):
    from datetime import date, timedelta
    mode,term,stamp = request
    rows = []
    def result(message):
        return dict(answer=message,rows=rows,groups=[],subject=rows[0]['id'] if len(rows)==1 else None,
                    trace=dict(route='network search',models=[],ids=[r['id'] for r in rows]))
    cutoff = None
    if stamp:
        try:
            day = date.fromisoformat(stamp)
            if day > date.today():
                return result('That date is in the future.')
            cutoff = (day+timedelta(days=1)).isoformat()+'T00:00:00.000Z'
        except (ValueError,OverflowError):
            return result('Use a calendar date in YYYY-MM-DD format.')
        start = db.execute('SELECT min(recorded_at) FROM evidence_versions').fetchone()[0]
        if not start or cutoff <= start:
            return result('No database history for that date.'+(' Recording began on '+start[:10]+'.' if start else ''))
    names,edges = snapshot(db,cutoff)
    if mode=='timeline':
        ids = [i for i,name in names.items() if str(i)==term or name.casefold()==term]
        if not ids:
            ids = [i for i,name in names.items() if set(term.split())<=set(name.casefold().split())]
        if len(ids)>1:
            return result('Which person did you mean? '+', '.join(names[i] for i in ids))
        if not ids:
            return result('No visible contact matched that name at the requested time.')
    else:
        ids = sorted(names,key=lambda i:names[i].casefold())
    for i in ids:
        hits = []
        for e in sorted(edges[i],key=lambda e:e['day'],reverse=True):
            if mode=='emailed' and (e['kind']!='Email' or e['day'][:len(term)]!=term):
                continue
            if mode=='links' and e.get('weight',0)<2:
                continue
            label = e['kind'].replace('_',' ')
            text = f"{label} — {e['value']}"
            if 'valid_from' in e:
                text += f" ({e['valid_from']} to {e['valid_to']})"
            refs = ', '.join('E'+str(key) for key in e['evidence'])
            hits.append(dict(text=text,day=e['day'],ref=e['source']+' · '+refs))
        if hits:
            rows.append(dict(id=i,name=names[i],hits=hits))
    if not rows:
        return result('No matching evidence for that period.')
    if mode=='emailed':
        return result('Linked recipients of sent mail in '+term+'.')
    return result(('Recorded by the end of '+stamp+' UTC. ' if stamp else '')+
                  'Dates show source or entry dates. Only explicit periods describe duration.')
