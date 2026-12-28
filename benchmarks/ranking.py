"""Known synthetic structure. One hidden peer per query. No direct ties shown."""
import json
from random import Random
from statistics import mean

from network_demon import graph

MODES = ('insertion', 'count', 'rarity')


def fixture(seed, n=96):
    rng = Random(seed)
    people = list(map(str, range(n)))
    rng.shuffle(people)
    nodes = {p: dict(kind='person', label=p) for p in people}
    edges, queries = [], []
    for i, p in enumerate(people):
        # Latent teams of six, four teams per large organisation.
        team, org = i // 6, i // 24
        group = people[team*6:team*6+6]
        large = people[org*24:org*24+24]
        peers = [rng.choice([q for q in options if q != p]) for options in (group, large, people)]
        queries.append((p, peers))
        # Noisy attendance, broad employer and unrelated prior workplace.
        contexts = [('employer', f'firm{org}'), ('former', f'old{rng.randrange(6)}'),
                    ('met', f'event{team if rng.random() < .8 else rng.randrange(n//6)}'),
                    ('met', f'meetup{rng.randrange(30)}')]
        for kind, target in contexts:
            nodes[target] = dict(kind='met' if kind == 'met' else 'company', label=target)
            edges.append(dict(source=p, target=target, kind=kind))
    rng.shuffle(edges)
    return dict(nodes=nodes, edges=edges), queries


def run(first_seed=0, seeds=20):
    scenarios = ('team', 'large_employer', 'random')
    stats = {name: {mode: [] for mode in MODES} for name in scenarios}
    for seed in range(first_seed, first_seed+seeds):
        data, queries = fixture(seed)
        for start, peers in queries:
            routes = list(graph.paths(data, start, depth=2))
            for mode in MODES:
                ranked = routes if mode == 'insertion' else graph.rank(data, routes, mode)
                order = list(dict.fromkeys(route['path'][-1] for route in ranked))
                for scenario, target in zip(scenarios, peers):
                    pos = order.index(target)+1 if target in order else None
                    stats[scenario][mode].append(pos)
    result = {}
    for scenario, values in stats.items():
        result[scenario] = {}
        for mode, ranks in values.items():
            result[scenario][mode] = dict(
                n=len(ranks), recall5=round(mean(bool(k and k <= 5) for k in ranks), 4),
                mrr=round(mean(1/k if k else 0 for k in ranks), 4))
    return result


if __name__ == '__main__':
    print(json.dumps(dict(development=run(), confirmation=run(1000, 50)), indent=2))
