"""Compare the same synthetic questions and pair lookups across revisions."""
import json
import resource
import sys
from statistics import median
from time import perf_counter
from contextlib import closing

from benchmarks.batch7 import save
from the_networker import conversation, store

CASES = [
    ('Who from River subsequently went to North?', ['Ada'], ['Bea','Cy','Dee']),
    ('Who attended both River and North?', ['Ada','Bea','Cy','Dee'], []),
    ('Who went from North University to River School?', ['Bea'], ['Ada','Cy','Dee']),
    ('Who worked at Oak in 2019?', ['Ada'], ['Cy','Bea']),
    ('Who worked at Oak in 2024?', ['Bea'], ['Cy','Ada']),
    ('Who studied at River in 2011?', ['Ada'], ['Bea','Cy','Dee']),
    ('Who is my strongest connection at Oak?', ['Ada'], ['Bea','Cy']),
    ('Who is my strongest connection in robotics?', ['Ada'], ['Bea','Cy']),
]


def fixture(db):
    for name,first,second,period in [('Ada','2010 to 2012','2013 to 2015','2018 to 2020'),
                                      ('Bea','2017 to 2019','2013 to 2015','2023 to 2025'),
                                      ('Cy','2012 to 2013','2013 to 2016','2010 to 2013')]:
        save(db,f'{name} attended River School from {first}. {name} attended North University from {second}. '
             f'{name} worked at Oak from {period}. {name} specialises in robotics.',name,former='Oak')
    save(db,'Ada loves chess.', 'Ada',1,interest='chess')
    with db:
        db.execute("UPDATE notes SET created='2025-05-01'")
        db.execute("UPDATE notes SET created='2025-05-02' WHERE id=4")
        db.execute("INSERT INTO contacts(name) VALUES ('Dee')")
        for org in ['River School','North University']:
            db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
                       VALUES (4,'education',?,?,'synthetic','','accepted')""",(org,org))


def check(db):
    fixture(db)
    outcomes = []
    for question,required,excluded in CASES:
        reply = conversation.answer(db,question)[0]
        outcomes.append(all(name+' (#' in reply for name in required)
                        and not any(name+' (#' in reply for name in excluded))
    print(json.dumps(dict(passed=sum(outcomes),outcomes=outcomes)))


def scale(db,n):
    with db:
        db.executemany("INSERT INTO contacts(name) VALUES (?)",((f'Person {i}',) for i in range(n)))
        db.executemany("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
            VALUES (?,'affiliation',?,'Synthetic','fixture','','accepted')""",
            ((i+1,f'Org {i//10}') for i in range(n)))
    ask = conversation.Session(db).answer if hasattr(conversation,'Session') else lambda q: conversation.answer(db,q)
    samples = []
    for i in range(6):
        start = perf_counter()
        reply = ask(f'How are Person {10*i} and Person {10*i+1} connected?')[0]
        samples.append(round((perf_counter()-start)*1000,3))
        assert 'Possible link' in reply and f'Org {i} (company)' in reply
    print(json.dumps(dict(people=n,first_ms=samples[0],median_next_ms=median(samples[1:]),
                          peak_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/
                                         (1024**2 if sys.platform=='darwin' else 1024),1))))


if __name__=='__main__':
    with closing(store.connect(':memory:')) as db:
        scale(db,int(sys.argv[1])) if len(sys.argv)>1 else check(db)
