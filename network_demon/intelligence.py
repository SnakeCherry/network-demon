"""Evidence-only queries. Keep recording dates distinct from affiliation periods."""
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from itertools import product
import re

from . import lookup, store, temporal

JOBS = {'affiliation','employer','former'}
SCHOOL = {'education'}
BOTH = re.compile(r'who (?:attended|studied at|went to) both (.+?) and (.+)',re.I)
ORDER = re.compile(r'who (?:went from (.+?) to (.+)|from (.+?) (?:subsequently|later|then) (?:went to|attended|studied at|worked at) (.+))',re.I)
WHEN = re.compile(r'who (worked at|worked for|studied at|attended) (.+) in ('+temporal.POINT+r')',re.I)
STRONG = re.compile(r"who (?:is|are) my (?:strongest|best documented) connections? (at|in|into|for) (.+)",re.I)


def normal(text):
    return ' '.join(text.casefold().replace('’',"'").split())


def organization(entries, value):
    target = normal(value)
    if target in entries:
        return target
    matches = [org for org in entries if ' '+target+' ' in ' '+org+' ']
    if len(matches)>1:
        raise ValueError('Which organisation? '+', '.join(sorted(matches)[:8]))
    return matches[0] if matches else target


def stints(entries):
    for item in entries:
        for period in item.get('periods') or [None]:
            yield item, period


def cite(entry, period=None):
    span = f" ({period['start']} to {period['end']})" if period else ''
    return f"{entry['value']}{span} · {lookup.citation(entry)}"


def timeline(profiles, first, second=None, *, kinds, ordered=False, point=None, destination=None, shown=None):
    by_org = defaultdict(lambda:defaultdict(list))
    for key, person in profiles.items():
        for entry in lookup.evidence(person):
            if entry['kind'] in kinds:
                by_org[normal(entry['value'])][key].append(entry)
    a = organization(by_org,first)
    right = by_org
    if destination:
        right = {org:{key:[e for e in entries if e['kind'] in destination]
                      for key,entries in people.items() if any(e['kind'] in destination for e in entries)}
                 for org,people in by_org.items()}
        right = {org:people for org,people in right.items() if people}
    b = organization(right,second) if second else None
    if a==b:
        raise ValueError('Choose two distinct organisations')
    candidates = set(by_org[a])
    if b:
        candidates &= right.get(b,{}).keys()
    lines, uncertain = [], Counter()
    for key in sorted(candidates):
        left = by_org[a][key]
        if point:
            year = dict(start=point if '-' in point else point+'-01',
                        end=point if '-' in point else point+'-12')
            options = [(temporal.relation(period,year),cite(item,period))
                       for item,period in stints(left)]
        elif ordered:
            options = [(temporal.precedes(x,y),cite(u,x)+' → '+cite(v,y))
                       for (u,x),(v,y) in product(stints(left),stints(right[b][key]))]
        else:
            options = [('definite',cite(left[0])+' + '+cite(right[b][key][0]))]
        hit = next((detail for state,detail in options if state in ('definite','overlap')),None)
        if hit:
            if shown is not None:
                shown.append(key)
            lines.append(f"{profiles[key]['name']} (#{key}) · {hit}")
        else:
            states = {state for state,_ in options}
            if 'possible' in states or 'unknown' in states:
                uncertain['imprecise dates' if 'possible' in states else 'missing dates'] += 1
    if not lines:
        lines.append('No confirmed matches for this question.')
    if uncertain:
        lines.append('Unconfirmed · '+', '.join(f'{v} with {k}' for k,v in uncertain.items()))
    if ordered:
        lines.append('Requires a recorded end before the next start. Import dates do not establish order.')
    return '\n'.join(lines)


def activity(profiles, preposition, topic, today=None):
    today = today or datetime.now(timezone.utc).date()
    allowed = JOBS if preposition.casefold()=='at' else JOBS | {'specialism','role','work','offer'}
    needle = normal(topic)
    ranked, unknown = [], 0
    for key,p in profiles.items():
        if p['held'] or p['blocked']:
            continue
        match = next((e for e in lookup.evidence(p) if e['kind'] in allowed and
                      (normal(e['value'])==needle if e['kind'] in JOBS else
                       re.search(r'(?<!\w)'+re.escape(needle)+r'(?!\w)',normal(e['value'])))),None)
        if not match:
            continue
        days = {date.fromisoformat(n['created'][:10]) for n in p['history'] if n.get('created')}
        days = {day for day in days if day<=today}
        if not days:
            unknown += 1
            continue
        weight = sum(2**(-((today-d).days)/365) for d in sorted(days))
        ranked.append((weight,key,days,match))
    if not ranked:
        return f'No eligible dated note history. {unknown} matching profiles have unknown activity.'
    best = max(r[0] for r in ranked)
    lines = ['Most documented activity · distinct note days, one-year half-life. Personal closeness is unknown.']
    for score,key,days,match in ranked:
        if score==best:
            lines.append(f"{profiles[key]['name']} (#{key}) · {len(days)} note days · last recorded {max(days)} · "
                         f"{lookup.LABELS[match['kind']]} · {cite(match)}")
    if unknown:
        lines.append(f'Unknown activity for {unknown} other matching profiles.')
    return '\n'.join(lines)


def answer(db,text,shown=None):
    for pattern in (BOTH, ORDER, WHEN, STRONG):
        match = pattern.fullmatch(text)
        if not match:
            continue
        profiles = store.network_profiles(db)
        if pattern is STRONG:
            return activity(profiles,*match.groups())
        if pattern is WHEN:
            return timeline(profiles,match[2],point=match[3],shown=shown,
                            kinds=JOBS if match[1].lower().startswith('worked') else SCHOOL)
        first,second = [v for v in match.groups() if v]
        destination = None
        if pattern is ORDER and match[3]:
            verb = text[len("who from ")+len(first):-len(second)].lower()
            if 'worked at' in verb:
                destination = JOBS
            elif 'attended' in verb or 'studied at' in verb:
                destination = SCHOOL
        return timeline(profiles,first,second,destination=destination,shown=shown,kinds=SCHOOL if pattern is BOTH else SCHOOL|JOBS,
                        ordered=pattern is ORDER)
