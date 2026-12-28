"""Compare frozen queries without modifying the baseline results."""
import json
from contextlib import closing
from time import perf_counter

from benchmarks import batch7
from network_demon import semantic, store


def main():
    with closing(store.connect(':memory:')) as db:
        batch7.skills(db)
        start = perf_counter()
        dev = batch7.skills_score(db, batch7.DEV, semantic.find)
        cold = perf_counter()-start
        start = perf_counter()
        final = batch7.skills_score(db, batch7.FINAL, semantic.find)
        warm = perf_counter()-start
    print(json.dumps(dict(time=batch7.temporal(84), time_check=batch7.temporal(99),
                          intro=batch7.introductions(), semantic=final, development=dev,
                          dev_seconds=round(cold, 2), final_seconds=round(warm, 2)), indent=2))


if __name__ == '__main__':
    main()
