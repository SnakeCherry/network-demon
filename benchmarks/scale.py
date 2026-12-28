"""Compare complete lookup results, SELECT counts and warm in-memory latency."""
import hashlib
import json
import math
from contextlib import closing
from statistics import median
from time import perf_counter

from network_demon import graph, lookup, store


def fill(db, n):
    with db:
        for i in range(1, n+1):
            db.execute('INSERT INTO contacts(name,blocked) VALUES (?,?)',
                       (f'Person {i}', i % 53 == 0))
            for j, kind in enumerate(('likes', 'specialism', 'work')):
                value = ['running', 'robotics', 'finance', 'design'][(i+j) % 4]
                text = f'Person {i} recorded {value} at Company {i % 23}'
                data = dict(employer=f'Company {i % 23}',
                            observations=[dict(kind=kind, value=value, quote=text)])
                key = db.execute("""INSERT INTO notes(contact,body,created)
                                  VALUES (?,?,'2026-01-01')""", (i, text)).lastrowid
                db.execute("INSERT INTO reviews VALUES (?,?,'accepted')", (key, json.dumps(data)))
            if i % 10 == 0:
                db.execute("INSERT INTO corrections(note,kind,old,new) VALUES (?,'work',?,'analytics')",
                           (key, value))
            if i % 19 == 0:
                db.execute("INSERT INTO tasks(note,kind,state) VALUES (?,'draft','paused')", (key,))
            db.execute("INSERT INTO images(contact,data,state) VALUES (?,?,'accepted')",
                       (i, json.dumps(dict(text='x'*1000))))


def measure(db, fn, repeats=25):
    statements = []
    db.set_trace_callback(statements.append)
    output = fn()
    db.set_trace_callback(None)
    times = []
    for _ in range(repeats):
        start = perf_counter()
        fn()
        times.append(1000*(perf_counter()-start))
    return dict(selects=sum(s.lstrip().upper().startswith(('SELECT','WITH')) for s in statements),
                median_ms=round(median(times), 3),
                p95_ms=round(sorted(times)[math.ceil(.95*repeats)-1], 3),
                digest=hashlib.sha256(json.dumps(output, sort_keys=True).encode()).hexdigest())


def main():
    import sys
    for size in (list(map(int, sys.argv[1:])) or [10, 25, 40]):
        with closing(store.connect(':memory:')) as db:
            fill(db, size)
            for label, fn in [('graph', lambda: graph.build(db)),
                              ('help', lambda: lookup.find(db, 'Who can help with robotics?'))]:
                print(json.dumps(dict(size=size, query=label, **measure(db, fn))), flush=True)


if __name__ == '__main__':
    main()
