"""Apply one explicit amendment after checking the active contact and exact evidence."""
import re
from . import contact_files, enrichment, friendships, identity, lookup, store

STALE='This detail has changed. Reopen the profile before editing.'


def validate(kind,value):
    if value is None:
        return
    if not isinstance(value,str) or not 1<=len(value.strip())<=1000 or not value.isprintable():
        raise ValueError('Enter a single detail of up to 1,000 characters.')
    value=value.strip()
    if kind in ('phone','email'):
        value=contact_files.normalize(kind,value)
        pattern=r'\+?\d{7,15}' if kind=='phone' else r'[^@\s?]+@[^@\s?]+\.[^@\s?]+'
        if not re.fullmatch(pattern,value):
            raise ValueError('Check the phone number or email address.')
    if kind=='website' and not re.fullmatch(r'https?://[^\s/]+(?:/\S*)?',value,re.I):
        raise ValueError('Enter a web address starting with https:// or http://.')
    return value


def change(db,key,item):
    ref,kind,old=(item.get(k) for k in ('ref','kind','old'))
    if not all(isinstance(v,str) for v in (ref,kind,old)) or 'replacement' not in item:
        raise ValueError('Choose a detail to change.')
    new=validate(kind,item['replacement'])
    if new==old:
        raise ValueError('Enter a different value.')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if store.contact(db,key)['name']!=item.get('person'):
            raise ValueError(STALE)
        if kind=='recap':
            row=db.execute('SELECT id FROM contact_memories WHERE contact=? AND summary=? AND id=?',
                           (key,old,ref)).fetchone()
            if not row:
                raise ValueError(STALE)
            db.execute('DELETE FROM chat_followups WHERE memory=?',(row['id'],))
            if new:
                if db.execute('SELECT 1 FROM contact_memories WHERE contact=? AND summary=?',(key,new)).fetchone():
                    raise ValueError('This summary is already saved.')
                db.execute('UPDATE chat_memories SET summary=? WHERE id=?',(new,row['id']))
            else:
                db.execute('DELETE FROM chat_memories WHERE id=?',(row['id'],))
        elif kind=='friendship':
            other=item.get('other')
            if type(other)!=int or (new and new not in friendships.LEVELS):
                raise ValueError('Choose a relationship.')
            pair=sorted((key,other))
            row=db.execute('SELECT weight,updated FROM active_friendships WHERE a=? AND b=?',pair).fetchone()
            if not row or row['updated']!=ref or friendships.LEVELS[row['weight']-1]!=old:
                raise ValueError(STALE)
            if new:
                db.execute('UPDATE friendships SET weight=?,updated=CURRENT_TIMESTAMP WHERE a=? AND b=?',
                           (friendships.LEVELS.index(new)+1,*pair))
            else:
                db.execute('DELETE FROM friendships WHERE a=? AND b=?',pair)
        else:
            entries=list(lookup.evidence(store.profile(db,key)))
            fact=next((e for e in entries if e['kind']==kind and e['value']==old and lookup.citation(e)==ref),None)
            if not fact or fact.get('derived') or fact.get('position',{}).get('inferred'):
                raise ValueError(STALE)
            if new and any(e['kind']==kind and e['value']==new for e in entries):
                raise ValueError('That detail is already saved.')
            if fact.get('claim'):
                source=fact['citation']
                if kind=='memory':
                    event=-fact['claim']
                    for member, in db.execute('SELECT contact FROM event_members WHERE event=?',(event,)):
                        identity.invalidate(db,(member,member))
                    if new:
                        db.execute('UPDATE shared_events SET value=?,version=version+1 WHERE id=?',(new,event))
                    else:
                        db.execute('DELETE FROM shared_events WHERE id=?',(event,))
                elif new and source.startswith(('workcheck:', 'position:', 'export:position:')):
                    # Keep this field attached to the same position.
                    db.execute('UPDATE claims SET value=?,quote=?,decided=CURRENT_TIMESTAMP WHERE id=?',
                               (new,'Corrected by you · '+new,fact['claim']))
                else:
                    db.execute("UPDATE claims SET state='revoked',decided=CURRENT_TIMESTAMP WHERE id=?",(fact['claim'],))
                    if new:
                        source=('current-study:' if source.startswith('current-study:') else '')+'correction:'+str(fact['claim'])
                        added=db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
                            VALUES (?,?,?,?,?,?,'accepted',?,CURRENT_TIMESTAMP)""",
                            (key,kind,new,new,source,enrichment.revision(db,key),fact['created']))
                        if kind=='connection':
                            from . import contact_links
                            contact_links.bind(db,added.lastrowid,contact_links.resolve(db,key,new,item.get('target')))
            else:
                event=next(e for e in store.profile(db,key)['history'] if e['id']==fact['note'])
                if kind=='likes' and old==event['facts'].get('interest') and not any(
                        x['kind']=='likes' and x['value']==old for x in event['observations']):
                    kind='interest'
                identity.apply_change(event,dict(kind=kind,old=old,new=new))
                db.execute('INSERT INTO corrections(note,kind,old,new) VALUES (?,?,?,?)',(fact['note'],kind,old,new))
        identity.invalidate(db,(key,key))
    return dict(saved=True)
