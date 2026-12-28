"""Same expertise questions as Batch 12. Optional export topics are the test terms."""
from contextlib import closing
import json
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import perf_counter

from benchmarks.batch7 import FINAL, skills
from benchmarks.models12 import measure
from network_demon import mobile,store


def run(db,folder):
    skills(db)
    for policy in (False,'auto'):
        result = measure(db,policy)
        print(json.dumps(result),flush=True)
    for prepared in (False,True):
        start=perf_counter()
        path = folder/('prepared.json' if prepared else 'plain.json')
        mobile.export(db,path,topics=[q for q,_ in FINAL] if prepared else [])
        export_ms = round((perf_counter()-start)*1000,2)
        result=json.loads(check_output(['node','benchmarks/routing13.mjs',str(path)],input=json.dumps(FINAL),text=True))
        print(json.dumps(dict(prepared=prepared,export_ms=export_ms,bytes=path.stat().st_size,**result)))


if __name__=='__main__':
    with TemporaryDirectory() as folder, closing(store.connect(':memory:')) as db:
        run(db,Path(folder))
