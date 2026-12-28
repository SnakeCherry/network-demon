"""Aggregate-only evaluation of local vCards. Never opens the live database."""
import argparse
import hashlib
import json
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from time import perf_counter

from network_demon import contact_rules, graph, importer, import_review, mobile, store


def evaluate(files, rules):
    def sources():
        return [hashlib.sha256(path.read_bytes()).digest() for _,path in files]
    before = sources()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'scratch.db'
        with closing(store.connect(path)) as db:
            preview = importer.run(db,files,rules=rules)
            assert not db.execute('SELECT 1 FROM contact_imports').fetchone()
            start = perf_counter()
            applied = importer.run(db,files,True,rules=rules)
            duration = perf_counter()-start
            assert dict(preview,applied=True)==applied
            state = import_review.snapshot(db)
            network = graph.build(db)
            graph.export_html(network,Path(tmp)/'map.html')
            school = Counter(e['target'] for e in network['edges'] if e['kind']=='education')
            assert len(mobile.snapshot(db)['people'])==applied['people']
            assert all(hashlib.sha256(r['payload']).hexdigest()==r['digest'] for r in
                       db.execute('SELECT * FROM import_photos'))
            def totals(conn):
                return {name:conn.execute('SELECT count(*) FROM '+name).fetchone()[0]
                        for name in ['contacts','claims','contact_imports','import_photos',
                                     'import_photo_links','notes','tasks']}
            original = totals(db)
        with closing(store.connect(path)) as db:
            again = importer.run(db,files,True,rules=rules)
            assert totals(db)==original
            assert not original['notes'] and not original['tasks']
            assert state==import_review.snapshot(db) and network==graph.build(db)
            assert not list(db.execute('PRAGMA foreign_key_check'))
            assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
            assert before==sources()
            return dict(counts=applied['counts'],seconds=round(duration,3),
                        replay=again['counts'],totals=original,companies=applied['companies'],
                        review=len(state['pending']),pending_facts=len(state['claims']),
                        education_counts=sorted(school.values()),
                        review_scores=Counter(max((c['score'] for c in r['candidates']),default=0)
                                              for r in state['pending']))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for source in ('apple','samsung'):
        parser.add_argument('--'+source,type=Path,required=True)
    args = parser.parse_args()
    print(json.dumps(evaluate(list(vars(args).items()),contact_rules.load()),indent=2))
