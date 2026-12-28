"""Make an offline map of fictional people. Does not open the user's database."""
import argparse
from contextlib import closing
from pathlib import Path

from network_demon import graph, store
from tests.test_intent import proposal

CASES = [
    ('Maya Chen', 'Maya Chen worked at Northstar. She knows Lee Hall. She specialises in robotics.',
     dict(former='Northstar')),
    ('Lee Hall', 'Lee Hall works at Finch. He enjoys hiking. He knows Priya Shah.', dict(employer='Finch')),
    ('Priya Shah', 'Priya Shah works at Arc Labs. She loves jazz. She specialises in product design.',
     dict(employer='Arc Labs')),
    ('Eva Reed', 'Eva Reed worked at Arc Labs. She offered to introduce me to Daniel Park.',
     dict(former='Arc Labs')),
    ('Daniel Park', 'Daniel Park works at Northstar. He loves jazz.', dict(employer='Northstar')),
    ('Jon Bell', 'Jon Bell works at Finch. He worked with Eva Reed.', dict(employer='Finch')),
]


def sample():
    with closing(store.connect(':memory:')) as db:
        for name, body, fields in CASES:
            note = store.capture(db, body)
            store.propose(db, note, lambda *_: proposal(name=name, **fields))
            store.decide(db, note, True)
        return graph.build(db)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    graph.export_html(sample(), parser.parse_args().output)
