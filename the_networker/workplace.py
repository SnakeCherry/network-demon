"""A person's checked position is a dated observation, never a permanent status."""
from datetime import date
import uuid

from . import store, enrichment, identity, affiliations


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
    if affiliations.title_only(company):
        raise ValueError('Put the job title in the role field and enter the organisation as employer.')
    if affiliations.is_student(role):
        raise ValueError('Record the school in Chat as education. Use this form for a job held there.')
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
