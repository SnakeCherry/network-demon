"""Fixed synthetic cases. Evaluation uses accepted synthetic reviews, no private ledger."""
import json
from contextlib import closing
from random import Random

from the_networker import graph, lookup, store
from tests.test_intent import proposal

SKILLS = [
    'natural language processing', 'computer vision', 'renewable energy', 'financial accounting',
    'user experience design', 'robotics', 'machine learning', 'architectural design',
    'translation', 'recruitment', 'supply chain logistics', 'urban planning',
    'digital marketing', 'marine ecology', 'JavaScript', 'solar power',
]
DEV = [('NLP', 1), ('image recognition', 2), ('hiring staff', 10),
       ('robotics', 6), ('baking bread', None), ('playing the piano', None)]
FINAL = [('language technology', 1), ('ML', 7), ('bookkeeping', 4), ('UX design', 5),
         ('designing buildings', 8), ('translating documents', 9), ('freight distribution', 11),
         ('town planning', 12), ('online advertising', 13), ('ocean ecosystems', 14),
         ('photovoltaics', 16), ('computer vision', 2), ('robotics', 6),
         ('Java', None), ('wildlife photography', None), ('guitar lessons', None),
         ('wedding catering', None), ('playing cricket', None), ('jazz drums', None)]

# Names are fixed. Each tuple lists source, statement, date and expected first intermediary.
INTRO = [
    ([('Ben', 'Ben offered to introduce me to Liz.', '2025-01-01')], 'Ben'),
    ([('Ben', 'Ben knows Liz.', '2025-07-01')], 'Ben'),
    ([('Liz', 'Liz offered to introduce me to Ben.', '2025-07-01')], None),
    ([('Ben', 'Ben knows Kay.', '2025-02-01'), ('Kay', 'Kay knows Liz.', '2025-05-01')], 'Kay'),
    ([('Ben', 'Ben knows Liz.', '2025-07-01'), ('Kay', 'Kay knows Liz.', '2020-05-01')], 'Ben'),
    ([('Ben', 'Ben offered to introduce me to Liz.', '2025-07-01'),
      ('Kay', 'Kay offered to introduce me to Liz.', '2020-05-01')], 'Ben'),
    ([('Ben', 'Ben offered to introduce me to Liz.', '2025-03-01'),
      ('Kay', 'Kay knows Liz.', '2025-07-01')], 'Ben'),
    ([('Ben', 'Ben knows Liz.', '2025-07-01'), ('Kay', 'Kay knows Liz.', '2025-06-01')], 'Kay'),
    ([('Ben', 'Ben offered to introduce me to Liz.', '2025-07-01')], None),
    ([('Ben', 'Ben offered to introduce me to Liz.', '2025-07-01')], None),
    ([('Ben', 'Ben offered to introduce me to Liz.', '2027-07-01')], None),
    ([], None),
]


def save(db, text, name, who=None, **values):
    key = store.capture(db, text, who)
    store.propose(db, key, lambda *_: proposal(name=name, **values))
    return store.decide(db, key, True)


def skills(db):
    for i, skill in enumerate(SKILLS):
        name = 'Person' + chr(65+i)
        save(db, f'{name} specialises in {skill}.', name)
    save(db, 'Bea loves photography.', 'Bea', interest='photography')


def skills_score(db, cases, search):
    results = []
    for question, expected in cases:
        found = search(db, 'Who can help with ' + question + '?')
        results.append(dict(question=question, expected=expected,
                            first=found[0]['id'] if found else None))
    return results


def introductions():
    results = []
    for i, (notes, expected) in enumerate(INTRO):
        with closing(store.connect(':memory:')) as db:
            for name in ('Liz', 'Ben', 'Kay'):
                save(db, f'Met {name} at work.', name)
            for name, text, when in notes:
                save(db, text, name, store.matches(db, name)[0])
                db.execute('UPDATE notes SET created=? WHERE id=(SELECT max(id) FROM notes)', (when,))
            if i == 7:
                db.execute('UPDATE contacts SET blocked=1 WHERE name="Ben"')
            if i == 8:
                db.execute('UPDATE contacts SET blocked=1 WHERE name="Liz"')
            if i == 9:
                store.capture(db, 'Review this first.', 2)
            if hasattr(graph, 'recommend'):
                from datetime import date
                found = graph.recommend(graph.build(db), 'Liz', date(2026, 1, 1))
                first = found[0]['name'] if found else None
            else:
                found = lookup.find(db, 'Who can introduce me to Liz?')
                first = found[0]['name'] if found else None
            results.append(dict(case=i, expected=expected, first=first))
    return results


def temporal(seed, count=60):
    rng = Random(seed)
    hits = 0
    for _ in range(count):
        with closing(store.connect(':memory:')) as db:
            start = rng.randint(1990, 2015)
            school = rng.choice([True, False])
            verb = 'studied at' if school else 'worked at'
            fields = {} if school else dict(former='Oak')
            save(db, f'Jo {verb} Oak from {start} to {start+4}.', 'Jo', **fields)
            offsets = [-8, 4, 1, None, 9]
            rng.shuffle(offsets)
            for name, offset in zip(('Ali', 'Bo', 'Cam', 'Dev', 'Eli'), offsets):
                dates = '' if offset is None else f' from {start+offset} to {start+offset+4}'
                save(db, f'{name} {verb} Oak{dates}.', name, **fields)
            data = graph.build(db)
            paths = graph.rank(data, list(graph.paths(data, '1', depth=2)))
            hits += int(bool(paths) and int(paths[0]['path'][-1]) == 2+offsets.index(1))
    return dict(correct=hits, total=count)


if __name__ == '__main__':
    with closing(store.connect(':memory:')) as db:
        skills(db)
        print(json.dumps(dict(time=temporal(84), time_check=temporal(99),
                              intro=introductions(), semantic=skills_score(db, FINAL, lookup.find)), indent=2))
