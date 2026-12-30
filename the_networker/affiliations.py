"""Build typed, source-bound positions from accepted evidence.

An organisation can have students and staff. Never join a person's independent
roles and organisations just because the contact ID or provider is the same.
"""
from collections import defaultdict
import json
import re

from . import contact_rules

# Local rules can extend these. Do not turn arbitrary email domains into employers.
DEFAULT_INSTITUTIONS = {
    'Durham University': {'domains': ['durham.ac.uk'], 'aliases': ['University of Durham', 'Durham']}
}
SCHOOL = re.compile(r'\b(?:universit(?:y|é|ät)|college|school|polytechnic)\b', re.I)
STUDENT = re.compile(r'(?:.*\s)?(?:students?|undergraduate|postgraduate|doctoral candidate|ph\.?d\.? candidate)(?:\s+(?:of|in|at|studying)\s+.+)?$', re.I)
FACULTY = re.compile(r'\b(?:professor|lecturer|teaching fellow|research fellow|reader in)\b', re.I)
TITLE_ONLY = re.compile(r'(?:(?:assistant|associate|visiting|adjunct|senior|emeritus|full) )*(?:professor|lecturer|teaching fellow|research fellow|student)', re.I)


def normal(value):
    return ' '.join(value.casefold().split())


def role_key(value):
    """Search aliases, not replacements for source wording."""
    value = re.sub(r'\bprof(?:essor)?s?\b\.?', 'professor', normal(value))
    value = re.sub(r'\b(lecturer|fellow|teacher|researcher)s\b', r'\1', value)
    return re.sub(r'\basst\b\.?', 'assistant', value)


def latest_checks(entries):
    checked = [e for e in entries if e['kind']=='employer' and e.get('citation','').startswith('workcheck:')]
    latest = max((e['created'][:10] for e in checked),default=None)
    return [e for e in checked if e['created'][:10]==latest]


def is_student(value):
    return bool(STUDENT.fullmatch(normal(value)))


def title_only(value):
    return bool(TITLE_ONLY.fullmatch(role_key(value)))


def vocabulary():
    rules = {**DEFAULT_INSTITUTIONS, **contact_rules.load().get('institutions', {})}
    aliases, domains = {}, {}
    for name, details in rules.items():
        for key in [name, *details.get('aliases', [])]:
            aliases[normal(key)] = name
        for domain in details.get('domains', []):
            domains[normal(domain)] = name
    return aliases, domains


def _bind(org, role, basis, aliases):
    name = aliases.get(normal(org['value']), org['value'])
    title = role['value'] if role else ''
    kind = org['kind']
    if kind == 'affiliation' and not title and (SCHOOL.search(name) or normal(name) in aliases):
        kind = 'institution'
    if title and is_student(title):
        kind = 'education'
    org['position'] = dict(name=name, kind=kind, title=title, basis=basis)


def _receipt_pairs(data):
    if 'positions' in data:
        return data['positions']
    # Old address books did not retain numbered organisation columns.
    facts = data.get('facts', [])
    orgs = [v for k,v in facts if k == 'affiliation']
    roles = [v for k,v in facts if k == 'role']
    return [(orgs[0],roles[0])] if len(orgs) == len(roles) == 1 else []


def _mail(data, claims, domains):
    """A directory label or signature must belong to this attached address."""
    addresses = {c['value'].casefold() for c in claims if c['kind'] == 'email'}
    names = {domains.get(address.rpartition('@')[2]) for k,v in data.get('facts', []) if k == 'email'
             and (address := v.casefold()) in addresses}
    if len(names) != 1 or None in names:
        return
    name = names.pop()
    messages = data.get('mail', {})
    for c in claims:
        if c['kind'] != 'role' or not c['source'].startswith('import:sent-mail:'):
            continue
        origin, _, digest = c['source'][len('import:sent-mail:'):].partition(':')
        title = c['value']
        if origin == 'directory' and is_student(title):
            kind = 'education'
        elif origin == 'signature' and FACULTY.search(role_key(title)) and not is_student(title):
            if re.search(r'\b(?:former|retired|emeritus)\b',title,re.I) or (re.search(r'\b(?:at|university|college)\b', title, re.I) and normal(name) not in normal(title)):
                continue
            kind = 'affiliation'
        else:
            continue
        witness = [origin, title]
        if witness not in messages.get(digest, {}).get('roles', []):
            continue
        # Earlier versions stored only the first role claim for a repeated label.
        # Use subsequent occurrences on that same receipt, not dates of other mail.
        day = max((m.get('day', '') for m in messages.values() if witness in m.get('roles', [])), default='')
        c['position'] = dict(name=name, kind=kind, title=title, basis=origin, day=day, inferred=True)


def attach(db, people, key=None):
    """Annotate loaded claim copies in one pass. Never write inferred facts."""
    if not people:
        return
    aliases, domains = vocabulary()
    targets = set()
    for person in people.values():
        claims = person['claims']
        grouped = defaultdict(list)
        for c in claims:
            source = c['source']
            if c['kind'] in ('employer','former','affiliation','education'):
                _bind(c, None, 'record', aliases)
            if c['kind'] not in ('role','employer','affiliation','education','former'):
                continue
            if source.startswith(('workcheck:', 'position:', 'export:position:', 'image:')):
                grouped[source].append(c)
            elif source.startswith('import:') and c['kind'] in ('role', 'affiliation'):
                targets.add(person['id'])
        for source, fields in grouped.items():
            roles = [c for c in fields if c['kind'] == 'role']
            orgs = [c for c in fields if c['kind'] != 'role']
            if len(roles) == len(orgs) == 1:
                _bind(orgs[0], roles[0], source.partition(':')[0], aliases)
    if not targets:
        return
    statement = """SELECT contact, source, data FROM contact_imports WHERE state='attached'
                   AND source IN ('apple','google','samsung','linkedin','sent-mail')"""
    rows = db.execute(statement) if key is None else db.execute(statement+' AND contact=?', (key,))
    paired = defaultdict(dict)
    for contact, source, raw in rows:
        if contact not in targets:
            continue
        claims = people[contact]['claims']
        data = json.loads(raw)
        if source == 'sent-mail':
            _mail(data, claims, domains)
            continue
        accepted = {(c['kind'], c['value']): c for c in claims if c['source'] == 'import:'+source}
        for org, role in _receipt_pairs(data):
            left = accepted.get(('affiliation', org))
            right = accepted.get(('role', role))
            if left and right:
                paired[contact, left['id']][role] = (left, right)
    for candidates in paired.values():
        if len(candidates) == 1:
            org, role = next(iter(candidates.values()))
            _bind(org, role, 'receipt', aliases)
