"""A person's checked position is a dated observation, never a permanent status."""
from datetime import date
import uuid

from . import store, enrichment, identity


def save(db,key,item):
    if item.get('confirmed') is not True:
        raise ValueError('Confirm the person and current role first.')
    company,role,source=(item.get(k,'') for k in ('company','role','source'))
    if source not in ('linkedin','direct') or not all(
            isinstance(v,str) and len(v)<=160 and (not v or v.isprintable()) for v in (company,role)):
        raise ValueError('Enter one company and an optional job title.')
    company,role=company.strip(),role.strip()
    if not company:
        raise ValueError('Enter the employer.')
    today=date.today().isoformat()
    with db:
        db.execute('BEGIN IMMEDIATE')
        if store.contact(db,key)['name']!=item.get('person'):
            raise ValueError('Profile changed. Reopen this person before saving.')
        prefix='workcheck:'+source+':'
        existing=db.execute("""SELECT e.source FROM claims e LEFT JOIN claims r
            ON r.source=e.source AND r.contact=e.contact AND r.kind='role' AND r.state='accepted'
            WHERE e.contact=? AND e.kind='employer' AND e.state='accepted'
            AND e.value=? COLLATE NOCASE AND coalesce(r.value,'')=? COLLATE NOCASE
            AND e.source LIKE ? AND e.created=?""",(key,company,role,prefix+'%',today)).fetchone()
        if existing:
            return dict(saved=False,date=today)
        reference=prefix+uuid.uuid4().hex
        stamp=enrichment.revision(db,key)
        for kind,value in [('employer',company),('role',role)]:
            if value:
                db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
                    VALUES (?,?,?,?,?,?,'accepted',?,CURRENT_TIMESTAMP)""",
                    (key,kind,value,'Checked '+today+' · '+source+' · '+value,reference,stamp,today))
        identity.invalidate(db,(key,key))
    return dict(saved=True,date=today)


def durham_default(db,key):
    """Apply the user's Durham rule to structured affiliation evidence only."""
    import re
    name=store.contact(db,key)['name']
    rows=db.execute("SELECT kind,value FROM claims WHERE contact=? AND state='accepted'",(key,)).fetchall()
    if not (re.search(r'\bdurham\b',name,re.I) or any(
            (kind in ('relationship','education','affiliation','met') and re.search(r'\bdurham\b',value,re.I))
            or (kind=='email' and value.lower().endswith('@durham.ac.uk')) for kind,value in rows)):
        return
    employers=[value.casefold() for kind,value in rows if kind in ('employer','affiliation')]
    if 'durham university' in employers and any(k=='employer' and v.casefold()=='durham university' for k,v in rows):
        return
    state='pending' if set(employers)-{'durham university','durham'} else 'accepted'
    added=db.execute("""INSERT OR IGNORE INTO claims(contact,kind,value,quote,source,stamp,state,created,decided)
        VALUES (?,'employer','Durham University','Durham connection · your default employer rule',
        'import:durham-default',?,?,?,CASE WHEN ?='accepted' THEN CURRENT_TIMESTAMP END)""",
        (key,enrichment.revision(db,key),state,date.today().isoformat(),state))
    if added.rowcount:
        if state=='accepted':
            identity.invalidate(db,(key,key))
        return state
