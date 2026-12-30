"""Exercise the installed runtime with fictional records on an ephemeral port."""
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import urllib.request
import uuid

bundle=Path(sys.argv[1]).resolve()
resources=bundle/'Contents/Resources'
launcher=bundle/'Contents/MacOS/NetworkDemon'
runtime=plistlib.loads((resources/'Runtime.plist').read_bytes())
env=dict(os.environ,PATH=runtime['path'],ND_QR=str(launcher),ND_SERVER=runtime['server'])
qr=subprocess.run([launcher,'--qr'],input=b'https://example.invalid/',capture_output=True,check=True)
assert qr.stdout.startswith(b'\x89PNG')
with tempfile.TemporaryDirectory() as folder:
    db=Path(folder)/'test.sqlite3'
    server=subprocess.Popen([runtime['python'],'-B','-E','-s','-m','network_demon.workspace',
                            '--db',str(db),'--port','0'],env=env,cwd=resources,stdout=subprocess.PIPE)
    try:
        base=server.stdout.readline().decode().strip()
        def request(route,data=None,**headers):
            req=urllib.request.Request(base+route,data=data,headers={'Origin':base.split('/nd-')[0],**headers})
            with urllib.request.urlopen(req,timeout=150) as reply:
                return json.load(reply)
        def action(name,**kwargs):
            return request('action',json.dumps(dict(action=name,**kwargs)).encode(),**{'Content-Type':'application/json'})
        info=request('state')
        assert info['desktop'] and not info['profiles']['people']
        assert info["faces"] == (resources/"face-models").is_dir()
        if info["faces"]:
            photo=Path(folder)/"sample.heic"
            subprocess.run(["/usr/bin/sips","-s","format","heic",str(resources/"mobile/icon.png"),"--out",str(photo)],check=True,capture_output=True)
            assert request("upload",photo.read_bytes(),**{"X-Source":"photo-faces","Content-Type":"application/octet-stream"})["faces"]==[]
        print('Packaged UI server and QR ready. Text and speech availability',info['queue']['text'],info['queue']['speech'],flush=True)
        capture=dict(id=str(uuid.uuid4()),sent=1760000000,kind='text',data='Jo Hall likes chess.')
        payload=json.dumps(dict(format='nd-outbox-1',items=[capture])).encode()
        assert request('upload',payload,**{'Content-Type':'application/octet-stream','X-Source':'outbox'})['queued']==1
        action('process')
        note,=request('state')['queue']['notes']
        assert note['data']['name']=='Jo Hall'
        action('accept',id=note['id'],new=True)
        assert 'chess' in action('ask',question='What does Jo Hall like?',session='test')['answer']
        print('Capture, local interpretation, approval and recall passed')
    finally:
        server.terminate()
        server.wait(timeout=10)
