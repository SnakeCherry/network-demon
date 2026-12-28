"""Conservative endpoint bounds for explicit, source-backed affiliation statements."""
from datetime import date
import re

POINT = r"(?:19|20)\d\d(?:-(?:0[1-9]|1[0-2]))?"
STATEMENT = re.compile(
    rf"(?P<verb>worked at|worked for|studied at|attended) (?P<org>[\w&' -]+?)"
    rf"(?: in (?P<city>[\w -]+?))?(?: on the (?P<team>[\w -]+?) team)?"
    rf" from (?P<start>{POINT}) (?:to|through) (?P<end>{POINT})", re.I)


def bounds(value):
    year, _, month = value.partition('-')
    base = int(year)*12
    return (base+int(month),)*2 if month else (base+1, base+12)


def extract(note, name, facts):
    if not name:
        return []
    records = []
    for clause in re.split(r'[.!;\n]+', note):
        quote = clause.strip()
        prefix = re.match(rf"(?:{re.escape(name)}|she|he|they) ", quote, re.I)
        if not prefix:
            continue
        match = STATEMENT.fullmatch(quote[prefix.end():])
        if not match:
            continue
        data = match.groupdict()
        if bounds(data['start'])[0] > bounds(data['end'])[1]:
            continue
        kind = 'education'
        if data.pop('verb').lower().startswith('worked'):
            kind = next((k for k in ('former', 'employer')
                         if facts.get(k, '').casefold() == data['org'].casefold()), None)
            if not kind:
                continue
        records.append(dict(kind=kind, value=data.pop('org'), quote=quote, **data))
    return records


def relation(a, b):
    if not a or not b:
        return 'unknown'
    a0, a1 = bounds(a['start']), bounds(a['end'])
    b0, b1 = bounds(b['start']), bounds(b['end'])
    if a1[1] < b0[0] or b1[1] < a0[0]:
        return 'separate'
    # A start cannot follow its own end, even with mixed year/month precision.
    if min(a0[1], a1[1]) <= max(b0[0], b1[0]) and min(b0[1], b1[1]) <= max(a0[0], a1[0]):
        return 'overlap'
    return 'possible'


def compare(left, right):
    """Compare every pair of stints. Dates are inclusive at month resolution."""
    results = []
    for x in left:
        for y in right:
            for a in x.get('periods') or [None]:
                for b in y.get('periods') or [None]:
                    state = relation(a, b)
                    context = [k for k in ('city', 'team') if a and b and a.get(k)
                               and a[k].casefold() == (b.get(k) or '').casefold()]
                    results.append(({'overlap': 3, 'possible': 2, 'unknown': 1, 'separate': 0}[state],
                                    len(context) if state == 'overlap' else 0, state, context))
    return max(results)


def assess(route):
    for i, group in enumerate(route['evidence'][:-1]):
        if group[0]['kind'] in ('former', 'employer', 'affiliation', 'education'):
            next_group = route['evidence'][i+1]
            if group[0]['target'] == next_group[0]['target']:
                yield compare(group, next_group)


def reconcile(note, data, captured):
    """One explicitly ended stint cannot support two simultaneous job labels."""
    employer = data['employer']
    if not employer or note.casefold().count(employer.casefold()) != 1:
        return
    for entry in data['periods']:
        if entry['value'].casefold() != employer.casefold() or entry['kind'] == 'education':
            continue
        if bounds(entry['end'])[1] >= captured.year*12 + captured.month:
            continue
        if not data['former'] or data['former'] == employer:
            data['former'], data['employer'] = employer, ''
            data['evidence']['former'] = data['evidence'].pop('employer')
            entry['kind'] = 'former'


def precedes(a, b):
    """Strictly finished before the next stint started, at calendar-month precision."""
    if not a or not b:
        return 'unknown'
    end, start = bounds(a['end']), bounds(b['start'])
    if end[1] < start[0]:
        return 'definite'
    earliest_end = max(end[0], bounds(a['start'])[0])
    latest_start = min(start[1], bounds(b['end'])[1])
    return 'possible' if earliest_end < latest_start else 'excluded'
