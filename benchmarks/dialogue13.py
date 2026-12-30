"""Shared synthetic Mac/mobile cases, exact ordered IDs plus required evidence."""
import json
import re
from pathlib import Path
from contextlib import closing
from the_networker import store, conversation

CASES = json.loads(Path(__file__).with_suffix('.json').read_text())


def setup(db):
    with db:
        for i,(name,org,school,hobby,skill,blocked) in enumerate(CASES['people'],1):
            db.execute('INSERT INTO contacts(name,blocked) VALUES (?,?)',(name,blocked))
            for kind,value in zip(('affiliation','education','likes','specialism'),(org,school,hobby,skill)):
                db.execute("""INSERT INTO claims(contact,kind,value,quote,source,stamp,state)
                    VALUES (?,?,?,?,'fixture','','accepted')""",(i,kind,value,value))


def measure(db):
    session = conversation.Session(db)
    previous = None
    misses = []
    wrong = []
    for index,(q,want,detail) in enumerate(CASES['turns'],1):
        try:
            text,previous = session.answer(q,previous)
        except ValueError:
            previous,text = None,''
        ids = [int(v) for v in re.findall(r'\(#(\d+)\) · Notes',text)]
        if ids!=want or detail not in text:
            (wrong if ids else misses).append(index)
    return dict(runtime='Mac',turns=index,misses=misses,wrong=wrong,passed=index-len(misses)-len(wrong))


if __name__=='__main__':
    with closing(store.connect(':memory:')) as db:
        setup(db)
        print(json.dumps(measure(db)))
