"""Fictional four-source workload. No personal exports or model calls."""
import json
import tempfile
from contextlib import closing
from pathlib import Path
from time import perf_counter

from the_networker import importer, store


def run(folder, n=1000):
    files = []
    def write(source,header,rows):
        path = folder/source
        path.write_text(header+'\n'.join(rows)+'\n')
        files.append((source,path))
    write('linkedin','First Name,Last Name,Company,Email Address,Connected On\n',
          (f'Person,{i},Org {i%50},person{i}@example.org,2024' for i in range(n)))
    write('apple','',(f'BEGIN:VCARD\nFN:Person {i}\nEMAIL:person{i}@example.org\nTEL:+1202555{i:04d}\nEND:VCARD'
                      for i in range(n)))
    write('google','Name,Phone 1 - Value\n',(f'Person {i},+1202555{i:04d}' for i in range(n)))
    write('samsung','',(f'BEGIN:VCARD\nVERSION:2.1\nFN:Person {i}\nTEL;CELL:001202555{i:04d}\nEND:VCARD'
                        for i in range(n)))
    for mode in ['preview','apply','repeat']:
        with closing(store.connect(folder/'demo.db')) as db:
            start = perf_counter()
            report = importer.run(db,files,mode!='preview')
            elapsed = perf_counter()-start
            assert report['people']==n and report['shared_companies']==50
            assert report['counts']==(dict(rows=n*4,repeated=n*4) if mode=='repeat'
                                      else dict(rows=n*4,create=n,match=3*n))
            assert db.execute('SELECT count(*) FROM notes').fetchone()[0]==0
            print(json.dumps(dict(mode=mode,seconds=round(elapsed,3),**report)))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:
        run(Path(folder))
