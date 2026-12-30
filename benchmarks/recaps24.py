"""Exercise the packaged Mac import routes against a disposable ledger."""
import io,json,os,plistlib,subprocess,tempfile,urllib.request,zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
resources=root/'runs/Network Demon.app/Contents/Resources'
runtime=plistlib.loads((resources/'Runtime.plist').read_bytes())
buf=io.BytesIO()
with zipfile.ZipFile(buf,'w') as z:
    z.writestr('chat.md','# WhatsApp Chat Export: Jo')
    z.writestr('chat.txt','''[10/01/26, 9:57:07 AM] Jo: I finished building my solar-powered weather station yesterday.
[10/01/26, 9:58:07 AM] Me: Can I help you make a case for it next week?
[10/01/26, 9:59:07 AM] Jo: Yes, I am going to try 3D printing it at the university makerspace.
''')
with tempfile.TemporaryDirectory() as folder:
    server=subprocess.Popen([runtime['python'],'-B','-m','network_demon.workspace','--port','0','--db',folder+'/test.db'],
        env=dict(os.environ,ND_SERVER=runtime['server']),cwd=resources,stdout=subprocess.PIPE)
    try:
        url=server.stdout.readline().decode().strip()
        def request(route,data=None,**headers):
            req=urllib.request.Request(url+route,data=data,headers={'Origin':url.split('/nd-')[0],**headers})
            with urllib.request.urlopen(req,timeout=300) as response:
                return json.load(response)
        def upload(source,token=''):
            return request('upload',buf.getvalue(),**{'Content-Type':'application/octet-stream','X-Source':source,'X-Preview':token})
        result=upload('whatsapp-batch')
        print(result)
        assert result['pending']==1 and result['memories']>=1
        assert upload('whatsapp-batch')['recap_existing']==1
        data=request('data')
        row,=data['pending']
        assert 'recap' not in row
        request('decision',json.dumps(dict(action='new',id=row['id'],version=data['version'])).encode(),**{'Content-Type':'application/json'})
        search=request('action',json.dumps(dict(action='ask',session='original',question='Search WhatsApp for makerspace')).encode(),**{'Content-Type':'application/json'})
        assert search['rows'][0]['hits'][0]['original'] and 'makerspace' in search['rows'][0]['hits'][0]['text']
        items=request('recap/1')
        print(items)
        assert items and all(m['line']!=3 for m in items)
        preview=upload('whatsapp-1')
        assert upload('whatsapp-1',preview['confirmation'])['recap_existing']==1
        assert request('recap/1')==items
    finally:
        server.terminate()
        server.wait(timeout=10)
