"""Synthetic review workload. Compare raw pending records with grouped decisions."""
import json
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter
from network_demon import importer, import_review, store, insights


def run(root,n=100):
    files=[]
    for source in ['apple','samsung']:
        path=root/(source+'.vcf')
        cards=[]
        for i in range(n):
            detail = 'chess' if source=='apple' or i<80 else 'tennis'
            cards.append(f'BEGIN:VCARD\nFN:Person {i}\nEMAIL:p{i}@example.org\nORG:Org {i%10}\nNOTE:Likes: {detail}\nEND:VCARD')
        path.write_text('\n'.join(cards))
        files.append((source,path))
    with closing(store.connect(root/'test.db')) as db:
        importer.run(db,files,True)
        initial=db.execute("SELECT count(*) FROM claims WHERE state='pending'").fetchone()[0]
        start=perf_counter()
        snap=import_review.snapshot(db)
        duration=perf_counter()-start
        assert (initial,len(snap['claims']))==(200,120)
        assert sum(len(row['sources']) for row in snap['claims'])==initial
        assert len(snap['insights'])==n
        for action in ('accept','reject'):
            row=next(r for r in snap['claims'] if len(r['sources'])==2)
            import_review.decide(db,dict(version=snap['version'],id=row['id'],contact=row['contact'],action=action))
            snap=import_review.snapshot(db)
        item=snap['insights'][0]
        insights.dismiss(db,item['id'],item['suggestions'][0]['fingerprint'])
        expected=import_review.snapshot(db)
    with closing(store.connect(root/'test.db')) as db:
        assert importer.run(db,files,True)['counts']['repeated']==n*2
        assert import_review.snapshot(db)==expected
        assert db.execute('SELECT count(*) FROM tasks').fetchone()[0]==0
        assert db.execute('SELECT count(*) FROM notes').fetchone()[0]==0
        print(json.dumps(dict(people=n,claims=initial,decisions=120,snapshot_ms=round(duration*1000,2),
                         replay_unchanged=True)))


if __name__=='__main__':
    with TemporaryDirectory() as folder:
        run(Path(folder))
