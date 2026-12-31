"""Read-only local lookup. Match evidence across encounters, never across identities."""
import re

from . import store, affiliations

LABELS = {
    'followup':'Follow up',
    'memory':'Shared memory', 'location':'Location', 'detail':'Profile note', 'email_context':'Connection from sent mail', 'email_topic':'Sent email',
    'contact_note': 'Imported note',
    'invitation': 'LinkedIn invitation', 'exchange': 'Exchanged messages',
    'connected_on': 'Connected on LinkedIn',
    'institution': 'Institution (role unknown)', 'affiliation': 'Reported affiliation', 'email': 'Email', 'phone': 'Phone', 'website': 'Website',
    'relationship': 'How you know them', 'met': 'Met', 'specialism': 'Specialises in',
    'connection': 'Named connection', 'work': 'Work', 'role': 'Role', 'employer': 'Employer at the time',
    'education': 'Studied at', 'former': 'Past employer', 'offer': 'Offered help', 'introduction': 'Offered introduction',
    'likes': 'Likes', 'dislikes': 'Dislikes', 'past_interest': 'Past interest',
    'experience': 'Shared experience', 'shared_plan': 'Plans discussed',
    'shared_topic': 'Both mentioned', 'relationship_event': 'Relationship change',
    'recurring': 'Recurring topic',
    'discussion': 'Discussed', 'promise': 'You promised or offered',
}
HELP = ('offer', 'specialism', 'work', 'role', 'introduction', 'employer', 'former', 'affiliation')
CURRENT_WORK = re.compile(r'^who (?:currently works?|works? now|still works?|is currently employed) (?:at|for) ',re.I)
QUESTIONS = [
    (r"(?:did i meet|have i met|i met|met) (?:at|through|during|via|in|on)", ('met',)),
    (r"(?:currently works?|works? now|still works?|is currently employed) (?:at|for)", ('employer',)),
    (r'shared memories about', ('memory',)),
    (r"runs|leads|heads", ("role",)),
    (r'(?:can|could|might) help(?: me)? (?:with|on)|can advise me on', HELP),
    (r'studied at|attended', ('education',)),
    (r'likes?|loves?|enjoys?|is interested in', ('likes',)),
    (r'speciali[sz]es in|is an expert in', ('specialism',)),
    (r'(?:works|worked|has worked) (?:at|for)|at', ('employer', 'former', 'affiliation')),
    (r'(?:can|offered to) introduce me to', ('introduction',)),
]


def citation(item):
    if item.get('kind')=='memory' or item.get('from_memory'):
        return item['citation']
    if item.get('weight'):
        return 'Confirmed by you'
    if item.get('claim'):
        return f"claim {item['claim']} · {item['citation']}"
    return f"note {item['note']}"


def recorded(profile):
    for c in profile.get('claims', []):
        if c['source']=='import:durham-default':
            continue
        entry = dict(kind=c['kind'], value=c['value'], quote=c['quote'], note=0,
                     claim=c['id'], citation=c['source'], created=c['created'])
        if c['kind']=='connection':
            target=c.get('bound_id')
            if target is not None:
                if not c.get('bound_name') or target==profile['id']:
                    continue
                entry['value']=c['bound_name']
                entry['target']=target
            else:
                entry['unresolved']=True
        if c['kind']=='memory':
            entry['speaker']=bool(c.get('speaker'))
            if entry['speaker'] and c.get('context_kind') in ('met','education') and c.get('context_name'):
                yield dict(entry,kind=c['context_kind'],value=c['context_name'],derived=True,
                           from_memory=c['value'])
            elif entry['speaker'] and not c.get('context_kind'):
                # A literal event predicate works even before the local semantic index is ready.
                place=re.match(r"(?:we|i)\s+(?:first\s+)?met\s+(?:at|in|through|during|on)\s+([^,.!?]+)",c['value'],re.I)
                if place:
                    yield dict(entry,kind='met',value=place[1],derived=True,from_memory=c['value'])
        position = c.get('position')
        if position and position.get('inferred'):
            # The original title remains editable. The institution link is a read-only projection.
            yield dict(entry, kind=position['kind'], value=position['name'], position=position,
                       created=position['day'] or entry['created'], derived=True)
        elif position:
            entry.update(position=position, kind=position['kind'])
        yield entry
    for kind, entries in profile['relationship'].items():
        yield from entries
    for event in reversed(profile['history']):
        for period in event.get('periods', []):
            if period['kind'] == 'education':
                yield dict(period, note=event['id'], created=event['created'], periods=[period])
        for kind in ('employer', 'former', 'affiliation', 'introduction', 'interest'):
            fact = event['facts'].get(kind)
            if not fact:
                continue
            if kind == 'introduction':
                value, quote = fact['name'], fact['evidence']
            elif kind == 'interest':
                # Keep older supported interests from compound sentences without
                # reintroducing superseded preferences.
                if any(item['kind'] in ('likes', 'dislikes', 'past_interest')
                       for item in event['observations']):
                    continue
                if any(entry['value'].casefold() == fact.casefold() and (entry['created'],entry['note']) >= (event['created'],event['id'])
                       for label in ('likes', 'dislikes', 'past_interest')
                       for entry in profile['relationship'].get(label, [])):
                    continue
                kind, value, quote = 'likes', fact, event['body']
            else:
                value, quote = fact, event['body']
            periods = [p for p in event.get('periods', []) if p['kind'] == kind]
            yield dict(kind=kind, **({'periods': periods} if periods else {}), corrected=any(c["kind"] == kind for c in event.get("corrections", [])),
                       note=event['id'], created=event['created'], value=value, quote=quote)


def evidence(profile):
    # Undated import claims cannot reactivate an explicitly ended preference.
    ended = {item['value'].casefold() for kind in ('dislikes','past_interest')
             for item in profile['relationship'].get(kind,[])}
    entries = list(recorded(profile))
    # Imported and Chat preferences are claims, independent of the note timeline.
    # A later correction must also affect profile projections and meeting prompts.
    preferences={}
    for item in entries:
        if item.get('claim') and item['kind'] in ('likes','dislikes','past_interest'):
            topic=item['value'].casefold()
            order=item['created'],item['claim'],item['kind']
            preferences[topic]=max(order,preferences.get(topic,order))
    latest = {}
    for item in entries:
        if item.get('citation')=='import:whatsapp' and item['kind'] in ('likes','past_interest'):
            topic=item['value'].casefold()
            latest[topic]=max(latest.get(topic,('',False)),(item['created'],item['kind']=='past_interest'))
    for item in entries:
        topic=item['value'].casefold()
        if item['kind']=='likes' and topic in preferences and preferences[topic][2]!='likes':
            continue
        if item['kind']=='relationship' and profile.get('former_owner_friend') and topic in ('friend','close friend','acquaintance'):
            continue
        if item.get('target') in profile.get('former_ids',()):
            continue
        if not item.get('target') and item['kind'] in ('connection','introduction') and ' '.join(topic.split()) in profile.get('former_connections',()):
            continue
        if topic in latest and item['kind'] in ('likes','past_interest'):
            if latest[topic][1] and item['kind']=='likes' and (
                    item.get('claim') or item['created'][:10]<=latest[topic][0]):
                continue
            if not latest[topic][1] and item.get('citation')=='import:whatsapp' and item['kind']=='past_interest':
                continue
        if item['kind']=='likes' and topic in ended:
            continue
        yield item


def describe(db, key):
    person = store.profile(db, key)
    person['held'] = store.held(db, key)
    return _describe(person)


def _describe(person):
    key = person['id']
    if person['blocked']:
        status = 'Outreach blocked'
    elif person['held']:
        status = 'Outreach on hold'
    else:
        status = None
    entries = list(evidence(person))
    entries.sort(key=lambda item: (list(LABELS).index(item['kind']), -item['note']))
    days = sorted({item['created'][:10] for item in person['history'] if item.get('created')})
    return dict(id=key, name=person['name'], status=status, entries=entries,
                encounters=len(person['history']),
                note_days=len(days), latest=days[-1] if days else None)


def unique_contact(db, name):
    matches = store.matches(db, name.strip())
    if len(matches) != 1:
        raise ValueError("Need one exact name. Check person or contacts and use --contact ID")
    return matches[0]


def people(db, identity):
    if identity.isdecimal():
        keys = [int(identity)]
    else:
        keys = store.matches(db, identity) or store.candidates(db, identity)
    return [describe(db, key) for key in keys]


def parse(question):
    text = re.sub(r'^who\s+', '', question.strip().rstrip('?'), flags=re.I)
    kinds = tuple(LABELS)
    for pattern, fields in QUESTIONS:
        prefix = re.match('(?:' + pattern + r')\s+', text, re.I)
        if prefix:
            kinds = fields
            text = text[prefix.end():]
            break
    if kinds == ('role',):
        text = affiliations.role_key(text)
    groups = []
    for alternative in re.split(r'\s+or\s+', text, flags=re.I):
        words = re.findall(r'[\w+#]+', alternative.casefold())
        terms = set(words) - {'and', 'a', 'an', 'the', 'my', 'with', 'in', 'for', 'of'}
        if not terms:
            raise ValueError('Give a topic, employer or interest')
        groups.append(terms)
    return kinds, groups


ORDINALS=dict(first='1st',second='2nd',third='3rd',fourth='4th',fifth='5th')
FILLER=set('who what where when did do does have i we me my with at on to in together a the of for during'.split())


def event_terms(text):
    return {'met' if w=='meet' else ORDINALS.get(w,w) for w in re.findall(r'\w+',text.casefold()) if w not in FILLER}


def same_place(words,groups):
    # Compare whole names after punctuation and spacing changes (e.g. RiverCon vs River Con).
    # Preserve order and repeated words. Never allow arbitrary in-word substring matches.
    def normal(s):
        return ''.join(re.findall(r'\w+',re.sub(r'^the\s+','',s.casefold())))
    return any(normal(name) and normal(words)==normal(name) for name in groups)


def find(db, question, *, scope=None):
    kinds, groups = parse(question)
    actionable = kinds in (HELP, ('introduction',))
    results = []
    events = []
    requested=event_terms(question) if kinds==tuple(LABELS) else set()
    profiles = store.network_profiles(db)
    if kinds == ('introduction',):
        target = re.split(r'introduce me to ', question.rstrip('?'), flags=re.I)[-1].strip()
        matches = [p for p in profiles.values() if p['name'].casefold() == target.casefold()]
        if any(p['held'] or p['blocked'] for p in matches) or len(matches) > 1:
            return []
    allowed = set(scope) if scope is not None else None
    for profile in profiles.values():
        if allowed is not None and profile["id"] not in allowed:
            continue
        person = _describe(profile)
        if actionable and person['status']:
            continue
        candidates = []
        entries = person['entries']
        if CURRENT_WORK.match(question.strip()):
            entries = affiliations.latest_checks(entries)
        for item in entries:
            if item['kind'] in kinds:
                value = item['value']
                if item['kind']=='role':
                    value = affiliations.role_key(value)
                elif 'position' in item:
                    value += ' '+item['position']['name']
                tokens = set(re.findall(r'[\w+#]+', value.casefold()))
                candidates.append((item, tokens))
        terms = set().union(*(words for _, words in candidates))
        if kinds==('met',):
            # The whole place must be backed by one encounter.
            places=re.split(r'\s+or\s+',re.sub(r'^who\s+(?:did i meet|have i met|i met|met) (?:at|through|during|via|in|on)\s+',
                                                '',question.strip(),flags=re.I),flags=re.I)
            hits=[e for e,words in candidates if any(group<=words for group in groups)
                  or same_place(e['value'],places)]
            if hits:
                results.append(dict(person,entries=hits))
            continue
        satisfied = [group for group in groups if group <= terms]
        if not satisfied:
            if requested:
                hits=[item for item,_ in candidates if item['kind']=='memory' and requested <= event_terms(item['value'])]
                if hits:
                    events.append(dict(person,entries=hits))
            continue
        wanted = set.union(*satisfied)
        hits = [item for item, words in candidates if words & wanted]
        hits.sort(key=lambda item: (kinds.index(item['kind']), -item['note']))
        results.append(dict(person, entries=hits))
    return sorted(results or events, key=lambda p: (kinds.index(p['entries'][0]['kind']),
                                         -p['entries'][0]['note'], p['id']))


def render(people):
    if not people:
        return 'No matching evidence in accepted notes.'
    lines = []
    for person in people:
        suffix = ' · ' + person['status'] if person['status'] else ''
        last = person['latest'][:10] if person['latest'] else 'unknown'
        lines.append(f"{person['name']} (#{person['id']}) · Notes {person['encounters']} · Days recorded {person['note_days']} · Last note {last}{suffix}")
        for item in person['entries']:
            tag = ' · derived' if item.get('derived') else ''
            for period in item.get('periods', []):
                tag += f" · {period['start']} to {period['end']}"
                if period.get('derived'):
                    tag += ' · derived'
            if item.get('match') == 'initials':
                tag += ' · matching initials'
            if item.get('match') == 'related':
                tag += f" · related wording · cosine {item['similarity']:.2f}"
            if item.get('corrected'):
                tag += ' · corrected'
            lines.append(f"  {LABELS[item['kind']]} · {item['value']}  "
                         f"[{item['created'][:10]} · {citation(item)}{tag}]")
            lines.append(f"    “{item['quote']}”")
        lines.append('')
    return '\n'.join(lines).rstrip()
