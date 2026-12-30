"""Local-only contact review. Keep personal evidence out of logs and static files."""
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets

from . import enrichment, importer, insights, identity


def snapshot(db):
    receipts, people = {}, {}
    for row in db.execute("""SELECT r.id,r.contact,l.digest FROM import_photo_links l
            JOIN contact_imports r ON r.id=l.receipt WHERE r.state!='skipped'"""):
        receipts.setdefault(row['id'],[]).append(row['digest'])
        if row['contact']:
            people.setdefault(row['contact'],set()).add(row['digest'])
    pending = list(importer.pending(db))
    for item in pending:
        item['photos'] = receipts.get(item['id'],[])
        for person in item['candidates']:
            person['photos'] = sorted(people.get(person['id'],[]))
    contacts = [dict(row,photos=sorted(people.get(row['id'],[]))) for row in
                db.execute('SELECT id,name FROM active_contacts ORDER BY name COLLATE NOCASE')]
    grouped = {}
    for r in db.execute("""
            SELECT c.*,a.name FROM claims c JOIN active_contacts a ON c.contact=a.id
            WHERE c.state='pending' AND (c.source LIKE 'import:%' OR c.source LIKE 'image:%') ORDER BY c.id"""):
        key = (r['contact'],r['kind'],r['value'],r['stamp'])
        if key not in grouped:
            grouped[key] = dict(r,differences=enrichment.conflicts(db,r),sources=[],related=[])
        else:
            grouped[key]['related'].append(r['id'])
        grouped[key]['sources'].append(dict(source=r['source'],quote=r['quote']))
    data = dict(pending=pending,contacts=contacts,claims=list(grouped.values()),insights=insights.report(db))
    data['version'] = sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
    return data


def decide(db, request):
    data = snapshot(db)
    if request.get('version') != data['version']:
        raise ValueError('The queue changed. Reload and check the evidence again.')
    action, key = request.get('action'),request.get('id')
    target = request.get('contact')
    if type(key) is not int or (target is not None and type(target) is not int):
        raise ValueError('Invalid decision')
    if action=='confirm-names':
        from .chat_identity import review_many
        review_many(db,request.get('pairs'))
    elif action in ('new','skip','link'):
        if (action=='link') != (target is not None):
            raise ValueError('Check the selected contact')
        result=importer.resolve(db,key,target,action=='skip',profile=request.get('profile') if action=='new' else None)
        if action=='new':
            return result
    elif action in ('accept','reject'):
        item = next((r for r in data['claims'] if r['id']==key and r['contact']==target),None)
        if not item:
            raise ValueError('Check the selected claim')
        enrichment.review(db,key,action,contact=target,confirm=request.get('confirm') is True,
                          related=item['related'])
    elif action=='edit-evidence':
        reference=request.get('reference')
        row=insights.report(db,key)[0]
        if not isinstance(reference,dict) or reference not in row['facts']:
            raise ValueError('Check the contact and current evidence')
        source=reference['source']
        entry=int(source.split()[1])
        if source.startswith('claim '):
            enrichment.review(db,entry,'revoke',contact=key)
        else:
            value=request.get('replacement')
            if value is not None and (not isinstance(value,str) or len(value)>240 or not value.isprintable()):
                raise ValueError('Enter one short fact')
            identity.correct(db,entry,reference['kind'],reference['value'],value)
    elif action=='dismiss':
        insights.dismiss(db,key,request.get('fingerprint'))
    elif action=='fill':
        insights.fill(db,key,request.get('fingerprint'),request.get('value'))
    else:
        raise ValueError('Unknown decision')


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self, data, mime='application/json', status=200):
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        policy = getattr(self.server,'policy',"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Security-Policy',policy)
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.headers.get('Host')==self.server.address and self.path.startswith(self.server.prefix)

    def do_GET(self):
        if not self.allowed():
            return self.reply(b'',status=404)
        route = self.path[len(self.server.prefix):]
        if route=='new-profile.mjs':
            return self.reply((Path(__file__).resolve().parents[1]/'mobile'/route).read_bytes(),'text/javascript')
        if route in ('','review.js'):
            file = Path(__file__).with_name('review.js' if route else 'review.html')
            return self.reply(file.read_bytes(), 'text/javascript' if route else 'text/html; charset=utf-8')
        if route=='data':
            return self.reply(json.dumps(dict(snapshot(self.server.db),trial=self.server.trial)).encode())
        if route.startswith('profile/') and route[8:].isdigit() and len(route)<28:
            try:
                return self.reply(json.dumps(insights.report(self.server.db,int(route[8:]))[0]).encode())
            except ValueError:
                return self.reply(b'{}',status=404)
        if route.startswith('image/'):
            row = self.server.db.execute('SELECT payload FROM import_photos WHERE digest=?',(route[6:],)).fetchone()
            if row:
                return self.reply(row[0],'image/png' if row[0].startswith(b'\x89PNG') else 'image/jpeg')
        return self.reply(b'',status=404)

    def do_POST(self):
        if (not self.allowed() or self.path!=self.server.prefix+'decision'
                or self.headers.get('Origin')!=getattr(self.server,'origin','http://'+self.server.address)
                or self.headers.get('Content-Type')!='application/json'):
            return self.reply(b'',status=403)
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0<size<=8192:
                raise ValueError('Invalid request size')
            request = json.loads(self.rfile.read(size))
            if not isinstance(request,dict):
                raise ValueError('Expected a decision')
            result=decide(self.server.db,request)
        except ValueError as exc:
            return self.reply(json.dumps(dict(error=str(exc))).encode(),status=409)
        return self.reply(json.dumps(result or {}).encode())


def serve(db,trial=False):
    with HTTPServer(('127.0.0.1',0),Handler) as server:
        server.db = db
        server.trial = trial
        server.prefix = '/'+secrets.token_urlsafe(24)+'/'
        server.address = '127.0.0.1:'+str(server.server_port)
        print('http://'+server.address+server.prefix,flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
