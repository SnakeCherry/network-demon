"""Same 19 expertise prompts, with embedding disabled and then explicitly enabled."""
import json
import sys
from contextlib import closing
from time import perf_counter

from benchmarks.batch7 import FINAL,skills
from the_networker import conversation, store


def measure(db,enabled):
    results = []
    for question,expected in FINAL:
        trace = {}
        start = perf_counter()
        reply,_ = conversation.answer(db,'Who can help with '+question+'?',related=enabled,trace=trace)
        first = int(reply.split('(#',1)[1].split(')',1)[0]) if '(#' in reply else None
        results.append(dict(question=question,expected=expected,first=first,**trace,
                            ms=round((perf_counter()-start)*1000,2)))
    return dict(semantic=enabled,correct=sum(row['expected']==row['first'] for row in results),
                model_calls=sum(bool(row['models']) for row in results),results=results)


if __name__=='__main__':
    with closing(store.connect(':memory:')) as db:
        skills(db)
        print(json.dumps(measure(db,False)))
        if '--semantic' in sys.argv:
            print(json.dumps(measure(db,True)))
