"""Private, atomic checkpoints. The desktop dashboard sees only counts."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

ROOT=Path.home()/'Library'/'Application Support'/'Networker Imports'


def write(path,data):
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
        json.dump(data,f)
    os.replace(f.name,path)


class Run:
    def __init__(self,service,output,profile,*,fresh=False,root=ROOT):
        root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.output=output
        self.status=root/(service+'.json')
        scope=hashlib.sha256(str((service,output,profile)).encode()).hexdigest()
        self.path=root/(scope+'.checkpoint')
        self.done={}
        self.paths=[]
        self.counts=dict(saved=0,resumed=0,groups=0,failed=0)
        if not fresh and self.path.exists():
            for key,(name,digest) in json.loads(self.path.read_text()).items():
                file=output/name
                if (Path(name).name==name and file.is_file() and not file.is_symlink()
                        and hashlib.sha256(file.read_bytes()).hexdigest()==digest):
                    self.done[key]=(name,digest)
                    self.paths.append(file)
        self.counts['resumed']=len(self.paths)
        if self.paths:
            print(f'Resuming with {len(self.paths)} verified files. Use --fresh to restart.')
        write(self.path,self.done)
        self.update('Exporting')

    def update(self,state,**counts):
        self.counts.update(counts)
        write(self.status,dict(state=state,updated=int(time.time()),**self.counts))

    def saved(self,key,path):
        self.done[key]=(path.name,hashlib.sha256(path.read_bytes()).hexdigest())
        write(self.path,self.done)
        self.update('Exporting',saved=len(self.done)-self.counts['resumed'])

    def finish(self,complete,counts):
        counts=dict(counts or {})
        errors=self.counts['failed']+counts.pop('failed',0)+counts.get('conflicts',0)
        counts.pop('groups',None)
        ok=complete and not errors
        self.update('Complete' if ok else 'Interrupted',failed=errors,**counts)
        if ok:
            self.path.unlink(missing_ok=True)


def dashboard(root=ROOT):
    result={}
    for service in ('WhatsApp','LinkedIn'):
        try:
            result[service]=json.loads((root/(service+'.json')).read_text())
        except (OSError,ValueError):
            continue
    return result
