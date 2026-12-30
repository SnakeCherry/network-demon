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
    for row in db.execute(f"""SELECT id,origin,locator,payload FROM evidence_versions
            WHERE {where} AND origin IN ('contacts','merges','deleted_contacts',
            'notes','reviews','corrections','contact_imports','mail_messages',
            'mail_recipients','chat_evidence','chat_memories') ORDER BY id""",args):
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
                source = 'Inferred default (unverified)'
            add(a,row['predicate'],b,row['observed_at'],source,[row['evidence_id']])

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
