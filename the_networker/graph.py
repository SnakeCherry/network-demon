"""Build a local graph on demand, so edits, withdrawals and merges take effect immediately."""
from collections import defaultdict, deque

from . import lookup, store, temporal, affiliations


def normal(text):
    return ' '.join(text.casefold().split())


def build(db):
    nodes, edges, unresolved = {}, [], []
    names = defaultdict(list)
    profiles,citations,links = store.network_profiles(db,include_edges=True)
    for row in profiles.values():
        key = str(row['id'])
        names[normal(row['name'])].append(key)
        nodes[key] = dict(label=row['name'], kind='person',
                          status='blocked' if row['blocked'] else
                          'held' if row['held'] else '')
    aliases,_ = affiliations.vocabulary()
    entries = {key: list(lookup.evidence(p)) for key,p in profiles.items()}
    def canonical(label):
        return aliases.get(normal(label),label)
    schools = {normal(canonical(e['value'])) for row in entries.values() for e in row
               if e['kind'] in ('education','institution') or
               (e['kind'] in ('employer','former','affiliation') and affiliations.SCHOOL.search(e['value']))}
    for key in list(nodes):
        for item in entries[int(key)]:
            kind, label = item['kind'], item['value']
            ref = dict(source=key, kind=kind, note=item['note'], date=item['created'][:10],
                       quote=item['quote'], corrected=item.get('corrected', False))
            if item.get('claim'):
                ref.update(claim=item['claim'], citation=item['citation'])
            ref['evidence_id'] = citations.get(('claims',item['claim']) if item.get('claim')
                                                else ('notes',item['note']))
            if item.get('periods'):
                ref['periods'] = item['periods']
            if item.get('position'):
                ref['position'] = item['position']
            if kind in ('employer', 'former', 'affiliation', 'education','institution','met', 'likes', 'specialism'):
                category = kind
                if kind in ('employer','former','affiliation','education','institution'):
                    label = canonical(label)
                    category = 'education' if normal(label) in schools else 'company'
                target = category + ':' + normal(label)
                nodes.setdefault(target, dict(label=label, kind=category))
            elif kind=='memory':
                target='memory:'+str(-item['claim'])
                nodes.setdefault(target,dict(label=label,kind='memory'))
            elif kind in ('connection', 'introduction'):
                targets = [str(item['target'])] if item.get('target') else names.get(normal(label), [])
                if item.get('unresolved') or item.get('unbound') or len(targets)!=1 or targets[0] not in nodes:
                    unresolved.append(dict(ref, name=label, candidates=targets))
                    continue
                target = targets[0]
                if target == key:
                    continue
            else:
                continue
            edges.append(dict(ref, target=target))
    from .friendships import LEVELS
    for a,b,w,stamp,eid in links:
        if a not in profiles or b not in profiles:
            continue
        edges.append(dict(source=str(a),target=str(b),kind='connection',weight=w,
                          evidence_id=eid,quote=LEVELS[w-1],date=stamp[:10],note=0,corrected=False))
    excluded = {str(k):list(map(str,p['former_ids'])) for k,p in profiles.items() if p.get('former_ids')}
    return dict(nodes=nodes, edges=edges, unresolved=unresolved, excluded=excluded)


def resolve(graph, text):
    name = normal(text).lstrip('#')
    nodes = graph['nodes']
    if name in nodes:
        return name
    if isinstance(graph, Prepared):
        found = graph.names.get(name,[])
    else:
        found = [key for key, node in nodes.items()
                 if node['kind'] in ('person', 'company', 'education') and normal(node['label']) == name]
    if not found:
        aliases,_ = affiliations.vocabulary()
        if name in aliases and name != normal(aliases[name]):
            return resolve(graph,aliases[name])
    if len(found) != 1:
        if found:
            raise ValueError('Ambiguous name. Use a specific ID from ' + ', '.join(found))
        raise ValueError(f'No exact contact or company named {text}. Check person or contacts.')
    return found[0]


GENERIC_MEETINGS = {
    'work', 'school', 'college', 'university', 'a conference', 'a meeting',
    'a party', 'the office', 'an event', 'online', 'a friend', 'my colleague',
}


def adjacency(graph):
    adjacent = defaultdict(dict)
    for edge in graph['edges']:
        if edge['kind'] in ('likes', 'specialism'):
            continue  # shared topics alone cannot establish a path
        a, b = edge['source'], edge['target']
        if edge['kind'] == 'met' and normal(graph['nodes'][b]['label']) in GENERIC_MEETINGS:
            continue
        for x, y in ((a, b), (b, a)):
            adjacent[x].setdefault(y, []).append(edge)
    return adjacent


class Prepared(dict):
    """Immutable by convention, owned by one interactive read session."""
    def __init__(self, db):
        super().__init__(build(db))
        self.names = defaultdict(list)
        for key,node in self['nodes'].items():
            if node['kind'] in ('person','company','education'):
                self.names[normal(node['label'])].append(key)
        self.adjacent = adjacency(self)


def paths(graph, start, end=None, depth=4):
    """Find shortest routes and retain distinct shared neighbours for each person."""
    if start == end:
        raise ValueError('Choose two different people')
    if not 1 <= depth <= 8:
        raise ValueError('Choose a depth from 1 to 8')
    adjacent = graph.adjacent if isinstance(graph, Prepared) else adjacency(graph)
    queue = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        here = path[-1]
        if len(path) > depth:
            continue
        for other in adjacent.get(here,{}):
            if other in path:
                continue
            route = path + [other]
            if other not in seen or len(route) <= 3:
                if other == end or (end is None and graph['nodes'][other]['kind'] == 'person'):
                    yield dict(path=route, evidence=[adjacent[x][y] for x, y in zip(route, route[1:])])
            if other not in seen:
                seen.add(other)
                if other != end:
                    queue.append(route)


def explain(graph, first, second=None, depth=None, order='count'):
    start = resolve(graph, first)
    end = resolve(graph, second) if second else None

    def label(key):
        node = graph['nodes'][key]
        if node['kind'] == 'person':
            status = f" · {node['status']}" if node['status'] else ''
            return f"{node['label']} (#{key}{status})"
        return f"{node['label']} ({node['kind']})"

    lines = []
    routes = list(paths(graph, start, end, depth if depth is not None else (4 if end else 2)))
    if not end:
        routes = rank(graph, routes, order)
    for route in routes:
        direct = len(route['path']) == 2 and any(
            e['kind'] == 'connection' for e in route['evidence'][0])
        title = 'Recorded relationship' if direct else 'Possible link'
        if route['path'][-1] in graph.get('excluded',{}).get(start,[]):
            title = 'Historical context only'
        lines.append(title + ' · ' + ' → '.join(map(label, route['path'])))
        for _, _, state, context in temporal.assess(route):
            text = {'overlap': 'Periods overlap', 'possible': 'Possible overlap at date boundary',
                    'separate': 'Recorded periods do not overlap', 'unknown': 'Dates incomplete'}[state]
            lines.append('  ' + text + (' · shared ' + ', '.join(context) if context else ''))
        for group in route['evidence']:
            for e in group:
                flag = ' · corrected' if e['corrected'] else ''
                lines.append(f"  {label(e['source'])} · {lookup.LABELS[e['kind']]} · "
                             f"{e['date']} · {lookup.citation(e)}{flag} · “{e['quote']}”")
    if not lines:
        lines.append('No supported path found within this depth.')
    if any(e['source'] in (start, end) for e in graph['unresolved']):
        lines.append('Some named connections lack a unique contact match. See graph for details.')
    if any(line.startswith('Possible link') for line in lines):
        lines.append('Shared workplaces, schools, meeting contexts and offers do not prove acquaintance.')
    return '\n'.join(lines)


def export_html(data, path):
    """Write a private, self-contained snapshot. Never interpret notes as HTML."""
    import json
    from pathlib import Path
    template = Path(__file__).with_name('map.html').read_text()
    payload = json.dumps({k:v for k,v in data.items() if k!='excluded'}).replace('<', r'\u003c')
    with path.open('x', encoding='utf-8') as output:
        output.write(template.replace('GRAPH_DATA', payload))


def rank(graph, routes, mode='count'):
    """Adamic–Adar on shared contexts. Repeated mentions add no weight."""
    from math import log
    if mode not in ('count', 'rarity'):
        raise ValueError("Choose count or rarity")
    people = defaultdict(set)
    for edge in graph['edges']:
        if edge['kind'] in ('employer', 'former', 'affiliation', 'education','institution', 'met'):
            people[edge['target']].add(edge['source'])
    supports = defaultdict(set)
    for route in routes:
        path = route['path']
        if len(path) == 3 and path[1] in people:
            supports[path[-1]].add(path[1])
    scores = {key: sum(1/log(len(people[c])) if mode == 'rarity' else 1
                       for c in sorted(contexts)) for key, contexts in supports.items()}

    def priority(route):
        path = route['path']
        explicit = len(path) == 2 and any(e['kind'] == 'connection'
                                          for e in route['evidence'][0])
        target = path[-1]
        period = min(temporal.assess(route), default=(1, 0))
        weight=max(e.get("weight",0) for e in route["evidence"][0]) if explicit else 0
        return (0 if explicit else len(path), -weight, -period[0], -period[1], -scores.get(target, 0),
                normal(graph['nodes'][target]['label']), target, path[1])
    return sorted(routes, key=priority)


def recommend(data, target, today=None, depth=3):
    """Best shortest route from each eligible contact, working backwards from the target."""
    from datetime import date, timezone, datetime
    today = today or datetime.now(timezone.utc).date()
    end = resolve(data, target)
    nodes = data['nodes']
    eligible = {k for k, v in nodes.items() if v['kind'] == 'person' and not v.get('status')}
    eligible.difference_update(data.get('excluded',{}).get(end,()))
    if end not in eligible:
        return []
    incoming = defaultdict(list)
    for edge in data['edges']:
        if edge['kind'] not in ('connection', 'introduction'):
            continue
        if edge['source'] not in eligible or edge['target'] not in eligible:
            continue
        if not edge.get('date') or date.fromisoformat(edge['date']) > today:
            continue
        incoming[edge['target']].append(edge)
        if edge.get('weight'):
            incoming[edge['source']].append(dict(edge,source=edge['target'],target=edge['source']))

    def preference(route):
        return (len(route), -min(strength(e) for e in route),
                tuple((e['target'], -e['note']) for e in route))

    def strength(e):
        # Evidence priority, not an estimate of trust. One year is a product heuristic.
        if e.get('weight'):
            return e['weight']
        age = (today - date.fromisoformat(e['date'])).days
        return (2 if e['kind'] == 'introduction' else 1) / (1 + age/365)

    best = {end: []}
    frontier = [end]
    for _ in range(depth):
        following = {}
        for key in frontier:
            for edge in incoming[key]:
                source = edge['source']
                if source in best:
                    continue
                route = [edge] + best[key]
                if source not in following or preference(route) < preference(following[source]):
                    following[source] = route
        if not following:
            break
        best.update(following)
        frontier = list(following)
    return [dict(id=k, name=nodes[k]['label'], edges=route,
                 oldest_days=max((today-date.fromisoformat(e['date'])).days for e in route))
            for k, route in sorted(((k, route) for k, route in best.items() if route),
                                   key=lambda pair: (preference(pair[1]), pair[0]))]


def introduction_report(data, target):
    results = recommend(data, target)
    if not results:
        return 'No eligible introduction path in accepted evidence.'
    lines = ['Check willingness first. Dates are note dates.']
    for item in results[:5]:
        route = item['edges']
        key = item['id']
        names = [f"{item['name']} (#{key})"] + [data['nodes'][e['target']]['label'] for e in route]
        lines.append(' → '.join(names) + f" · oldest evidence {item['oldest_days']} days ago")
        for edge in route:
            lines.append(f"  {lookup.LABELS[edge['kind']]} · {edge['date']} · {lookup.citation(edge)} · {edge['quote']}")
    return '\n'.join(lines)
