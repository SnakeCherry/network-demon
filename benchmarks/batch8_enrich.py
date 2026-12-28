"""Compare review suggestions on the frozen OCR fixtures."""
import json
from pathlib import Path
from contextlib import closing

from benchmarks.batch8_baseline import setup, stage, store, CARDS


def scores(pairs):
    return dict(correct_ids=sum(x is not None and x == y for x,y in pairs),
                wrong_ids=sum(y is not None and x != y for x,y in pairs),
                missed=sum(x is not None and y is None for x,y in pairs),
                deferred=sum(x is None and y is None for x,y in pairs))


if __name__ == '__main__':
    baseline = json.loads(Path(__file__).with_name('batch8_before.json').read_text())
    with closing(store.connect(':memory:')) as db:
        setup(db)
        pairs = [[expected, stage(db, text)['suggested_contact']] for text, expected in CARDS]
        assert [p[0] for p in pairs] == [p[0] for p in baseline['candidates']]
        print(json.dumps(dict(before=scores(baseline['candidates']), after=scores(pairs), candidates=pairs)))
