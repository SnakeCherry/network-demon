from datetime import date
from random import Random
import unittest

from benchmarks.batch7 import introductions
from the_networker import graph


class Paths(unittest.TestCase):
    def test_fixed_decisions(self):
        for row in introductions():
            self.assertEqual(row['first'], row['expected'], row)

    def test_best_route_against_exhaustive_paths(self):
        today = date(2026, 1, 1)
        for seed in range(40):
            rng = Random(seed)
            nodes = {str(i): dict(label=str(i), kind='person', status='held' if i==5 else '')
                     for i in range(7)}
            edges = [dict(source=i, target=j, kind=rng.choice(['connection','introduction']),
                          note=k, date=f'{rng.randrange(2020, 2028)}-01-01')
                     for k,(i,j) in enumerate((a,b) for a in nodes for b in nodes if a != b)
                     if rng.random() < .32]

            def cost(route):
                return len(route), max((365+(today-date.fromisoformat(e['date'])).days) /
                                       (2 if e['kind']=='introduction' else 1) for e in route)

            def enumerate_paths(path, route):
                if path[-1] == '0':
                    yield cost(route)
                elif len(route) < 3:
                    for e in edges:
                        if (e['source'] == path[-1] and e['target'] not in path
                                and e['target'] != '5' and e['date'] <= '2026-01-01'):
                            yield from enumerate_paths(path+[e['target']], route+[e])
            expected = {}
            for key in nodes.keys() - {'0','5'}:
                options = list(enumerate_paths([key], []))
                if options:
                    expected[key] = min(options)
            for order in (edges, edges[::-1]):
                actual = graph.recommend(dict(nodes=nodes, edges=order), '0', today)
                self.assertEqual({r['id']: cost(r['edges']) for r in actual}, expected)
