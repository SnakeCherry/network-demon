"""Build a local graph on demand, so edits, withdrawals and merges take effect immediately."""
from collections import defaultdict, deque

from . import lookup, store


def normal(text):
    return ' '.join(text.casefold().split())


def build(db):
    nodes, edges, unresolved = {}, [], []
    names = defaultdict(list)
    for row in db.execute('SELECT id,name,blocked FROM active_contacts ORDER BY id'):
        key = str(row['id'])
        names[normal(row['name'])].append(key)
        nodes[key] = dict(label=row['name'], kind='person',
                          status='blocked' if row['blocked'] else
                          'held' if store.held(db, row['id']) else '')
    for key in list(nodes):
        person = store.profile(db, int(key))
        for item in lookup.evidence(person):
            kind, label = item['kind'], item['value']
            ref = dict(source=key, kind=kind, note=item['note'], date=item['created'][:10],
                       quote=item['quote'], corrected=item.get('corrected', False))
            if kind in ('employer', 'former', 'met', 'likes', 'specialism'):
                category = 'company' if kind in ('employer', 'former') else kind
                target = category + ':' + normal(label)
                nodes.setdefault(target, dict(label=label, kind=category))
            elif kind in ('connection', 'introduction'):
                targets = names.get(normal(label), [])
                if len(targets) != 1:
                    unresolved.append(dict(ref, name=label, candidates=targets))
                    continue
                target = targets[0]
                if target == key:
                    continue
            else:
                continue
            edges.append(dict(ref, target=target))
    return dict(nodes=nodes, edges=edges, unresolved=unresolved)


def resolve(graph, text):
    name = normal(text).lstrip('#')
    nodes = graph['nodes']
    if name in nodes:
        return name
    found = [key for key, node in nodes.items()
             if node['kind'] in ('person', 'company') and normal(node['label']) == name]
    if len(found) != 1:
        if found:
            raise ValueError('Ambiguous name. Use a specific ID from ' + ', '.join(found))
        raise ValueError(f'No exact contact or company named {text}. Check person or contacts.')
    return found[0]


def paths(graph, start, end=None, depth=4):
    """Find shortest routes and retain distinct shared neighbours for each person."""
    if start == end:
        raise ValueError('Choose two different people')
    if not 1 <= depth <= 8:
        raise ValueError('Choose a depth from 1 to 8')
    adjacent = defaultdict(dict)
    for edge in graph['edges']:
        if edge['kind'] in ('likes', 'specialism'):
            continue  # shared topics alone cannot establish a path
        a, b = edge['source'], edge['target']
        for x, y in ((a, b), (b, a)):
            adjacent[x].setdefault(y, []).append(edge)
    queue = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        here = path[-1]
        if len(path) > depth:
            continue
        for other in adjacent[here]:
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


def explain(graph, first, second=None, depth=None):
    start = resolve(graph, first)
    end = resolve(graph, second) if second else None

    def label(key):
        node = graph['nodes'][key]
        if node['kind'] == 'person':
            status = f" · {node['status']}" if node['status'] else ''
            return f"{node['label']} (#{key}{status})"
        return f"{node['label']} ({node['kind']})"

    lines = []
    for route in paths(graph, start, end, depth if depth is not None else (4 if end else 2)):
        direct = len(route['path']) == 2 and any(
            e['kind'] == 'connection' for e in route['evidence'][0])
        title = 'Recorded relationship' if direct else 'Possible link'
        lines.append(title + ' · ' + ' → '.join(map(label, route['path'])))
        for group in route['evidence']:
            for e in group:
                flag = ' · corrected' if e['corrected'] else ''
                lines.append(f"  {label(e['source'])} · {lookup.LABELS[e['kind']]} · "
                             f"{e['date']} · note {e['note']}{flag} · “{e['quote']}”")
    if not lines:
        lines.append('No supported path found within this depth.')
    if any(e['source'] in (start, end) for e in graph['unresolved']):
        lines.append('Some named connections lack a unique contact match. See graph for details.')
    if any(line.startswith('Possible link') for line in lines):
        lines.append('Shared workplaces, meeting contexts and offers do not prove acquaintance or overlapping dates.')
    return '\n'.join(lines)


def export_html(data, path):
    """Write a private, self-contained snapshot. Never interpret notes as HTML."""
    import json
    from pathlib import Path
    template = Path(__file__).with_name('map.html').read_text()
    payload = json.dumps(data).replace('<', r'\u003c')
    with path.open('x', encoding='utf-8') as output:
        output.write(template.replace('GRAPH_DATA', payload))
