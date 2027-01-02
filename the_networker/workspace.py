"""A single browser workspace for the local ledger and offline clients."""
import argparse
from collections import OrderedDict
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import shutil
import sqlite3
import subprocess
import tempfile
import threading

from . import (contact_cleanup, contact_rules, conversation, images, importer, import_review,
               inbox, intake, mobile, phone_link, store, whatsapp, lookup, workplace, linkedin_context, insights)

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT/'mobile'
ASSETS = {'export.mjs':'text/javascript','skills/networker-recall/scripts/prepare.mjs':'text/javascript','newprofile.mjs':'text/javascript','index.html':'text/html; charset=utf-8','manifest.webmanifest':'application/manifest+json',
          'icon.png':'image/png','style.css':'text/css','app.mjs':'text/javascript','contacts.mjs':'text/javascript',
          'brief.mjs':'text/javascript','meeting.mjs':'text/javascript',
          'atlas.mjs':'text/javascript','relations.mjs':'text/javascript','profile.mjs':'text/javascript','recall.mjs':'text/javascript','workspace.mjs':'text/javascript','sw.js':'text/javascript'}
POLICY = ("default-src 'self'; media-src 'self' blob:; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'self'; "
          "object-src 'none'; base-uri 'none'; form-action 'none'")
MAX_UPLOAD = 128*1024*1024


def status(db):
    waiting = [dict(r) for r in db.execute("""SELECT id,kind,state,error,note,image FROM tg_inbox
        WHERE state IN ('queued','captured','failed') ORDER BY id""")]
    notes = [dict(id=r['id'],body=r['body'],contact=r['contact'],data=json.loads(r['data']))
             for r in db.execute("""SELECT n.id,n.body,n.contact,r.data FROM notes n JOIN reviews r ON n.id=r.note
                                    WHERE r.state='pending' AND (n.contact IS NULL OR n.contact NOT IN (SELECT contact FROM deleted_contacts)) ORDER BY n.id""")]
    pictures = [dict(id=r['id'],text=json.loads(r['data'])['text'])
                for r in db.execute("SELECT id,data FROM images WHERE state='pending' AND (contact IS NULL OR contact NOT IN (SELECT contact FROM deleted_contacts))")]
    tasks=[dict(r) for r in db.execute("""SELECT t.id,t.kind,t.state,c.name,n.body,
             json_extract(r.data,'$.due') AS due FROM tasks t JOIN notes n ON t.note=n.id
             JOIN active_contacts c ON n.contact=c.id JOIN reviews r ON r.note=n.id
             WHERE t.state IN ('pending','paused') AND r.state='accepted' ORDER BY due,t.id""")]
    return dict(waiting=waiting,notes=notes,pictures=pictures,tasks=tasks,
                text=bool(intake.TEXT.is_file() and shutil.which(os.environ.get('ND_SERVER','llama-server'))),
                speech=bool(shutil.which('whisper-cli') and shutil.which('ffmpeg') and
                            (intake.TURBO.is_file() or (intake.CACHE/'whisper-models/ggml-base.bin').is_file())))


def transcribe_upload(path):
    from . import voice
    with path.open('rb') as audio:
        header=audio.read(12)
    if not (header.startswith((b'OggS',b'\x1aE\xdf\xa3',b'RIFF',b'ID3',b'\xff\xfb')) or header[4:8]==b'ftyp'):
        raise ValueError('Choose a supported audio recording.')
    model=intake.TURBO if intake.TURBO.is_file() else intake.CACHE/'whisper-models/ggml-base.bin'
    text=voice.transcribe(path,model).strip()
    if not text:
        raise ValueError('No speech detected. Try recording again.')
    return dict(transcript=text)


def upload(db,raw,source,confirmation=None):
    with tempfile.TemporaryDirectory() as folder:
        path=Path(folder)/'transfer'
        path.write_bytes(raw)
        if source=='chat-voice':
            return transcribe_upload(path)
        if source=='outbox':
            return mobile.receive(db,path)
        if source not in ('apple','samsung','linkedin','google'):
            raise ValueError('Select a contact source')
        rules = contact_rules.load()
        preview=importer.run(db,[(source,path)],rules=rules)
        digest=hashlib.sha256(raw+json.dumps([source,rules,preview],sort_keys=True).encode()).hexdigest()
        if confirmation:
            if confirmation!=digest:
                raise ValueError('Preview changed. Check the import again.')
            return importer.run(db,[(source,path)],True,rules=rules)
        return dict(preview,confirmation=digest)


def action(server,item,*,planned=None):
    db=server.db
    name=item.get('action')
    if server.desktop and name=='set-icon':
        from . import contact_icons
        return contact_icons.upload(db,item)
    if server.desktop and name=='combine-contacts':
        from . import identity,contact_icons
        people=(item.get('keep'),item.get('duplicate'))
        keep,duplicate=(contact_icons.checked(db,p) for p in people)
        identity.merge(db,keep,duplicate,expected=people)
        return dict(id=keep)
    if server.desktop and name=='brief':
        from . import briefs
        return briefs.prepare(db,item)
    if server.desktop and name in ('encounter-matches','save-encounter'):
        from . import encounters
        if name=='encounter-matches':
            from .chat_route import candidate
            found=encounters.candidates(db,encounters.field(item.get('name'),160))
            return dict(people=[candidate(db,p['id']) for p in found[:12]],total=len(found))
        return encounters.save(server,item)
    if server.desktop and name=='confirm-link':
        from . import contact_links
        return contact_links.confirm(db,item.get('id'),item.get('claim'),item.get('target'),item.get('expected'))
    if server.desktop and name in ('phone-usb','phone-on','phone-off','phone-status','open-tailscale'):
        if name=='phone-usb':
            server.phone.android(server)
        elif name=='phone-on':
            server.phone.start(server)
        elif name=='phone-off':
            server.phone.stop()
        elif name=='open-tailscale':
            subprocess.run(['/usr/bin/open','-a','Tailscale'],check=True,timeout=8)
        if server.phone.child and server.phone.child.poll() is not None:
            server.phone.stop()
        return dict(url=server.phone.url,usb=bool(server.phone.usb))
    if server.desktop and name in ('rename-contact','delete-contact','restore-contact'):
        from . import identity
        return identity.edit_contact(db,name,item.get('id'),item.get('expected'),item.get('newName'))
    if server.desktop and name in ('cleanup-delete','cleanup-keep'):
        return contact_cleanup.decide(db,name,item.get('selected'))
    if server.desktop and name=='deleted-contacts':
        return [dict(r) for r in db.execute('''SELECT id,name,deleted_at FROM contacts JOIN deleted_contacts
                                               ON id=contact ORDER BY deleted_at DESC,id''')]
    if server.desktop and name in ('pair','add-phone','unlinked-phones'):
        from . import friendships,chat_identity
        if name=='pair':
            if not isinstance(item.get('revision'),str):
                raise ValueError('Please refresh before editing this relationship.')
            return friendships.set_link(db,item.get('left'),item.get('right'),item.get('label'),expected=item['revision'])
        if name=='add-phone':
            return friendships.add_phone(db,item.get('name'),item.get('number'),item.get('receipt'))
        return [dict(receipt=r['id'],number=number) for r in db.execute(
            "SELECT id,data FROM contact_imports WHERE source='whatsapp' AND state='pending'")
            if (number:=chat_identity.phone(json.loads(r['data'])))]
    if server.desktop and name=='save-export':
        from . import ingest
        return ingest.save(server,item)
    if server.desktop and name=='cancel-export':
        server.import_drafts.pop(str(item.get('token')),None)
        return dict(cancelled=True)
    if server.desktop and name=='save-photo':
        from . import photo_faces
        return photo_faces.save(server,item)
    if server.desktop and name=='cancel-photo':
        if isinstance(item.get('token'),str):
            server.photo_drafts.pop(item['token'],None)
        return dict(cancelled=True)
    if server.desktop and name=='save-capture':
        from . import chat_capture
        return chat_capture.save(server,item)
    if server.desktop and name=='cancel-capture':
        from . import chat_capture
        return chat_capture.cancel(server,item)
    if name=='ask':
        session=item.get('session')
        text=item.get('question')
        if not isinstance(session,str) or len(session)>80 or not isinstance(text,str) or len(text)>2000:
            raise ValueError('Check the question')
        sessions=server.sessions
        if session not in sessions:
            if len(sessions)>=8:
                sessions.popitem(last=False)
            sessions[session]=conversation.Session(db)
        if planned and planned[0]=='compound':
            from . import verified_search
            if not server.desktop:
                return dict(answer='Open the desktop app to search private originals.',rows=[],subject=None,
                            trace=dict(route='desktop only',models=[]))
            plan=planned[1]
            if plan:
                from . import chat_people
                from dataclasses import replace
                filters=[]
                for kind,term in plan.filters:
                    if kind in ('person','friend'):
                        key,prompt=chat_people.choose(db,term,item.get('choices'))
                        if prompt:
                            return dict(**prompt,rows=[],trace=dict(route='identity',models=[]))
                        if key:
                            term='#'+str(key)
                    filters.append((kind,term))
                plan=replace(plan,filters=tuple(filters))
            result=verified_search.search(db,plan)
            current=sessions[session]
            current.clear()
            current.ids=result['trace']['ids']
            current.focus=result['subject']
            current.version=current.revision()
            return result
        from . import friendships
        related=[]
        direct=friendships.query(db,text,related=related,private=server.desktop)
        if direct is not None:
            sessions[session].clear()
            return dict(answer=direct,rows=[],related=related,subject=None,trace=dict(models=[],route='relationships'))
        from . import study_search
        study=study_search.QUESTION.fullmatch(text.strip().rstrip('?.!'))
        if study:
            result=study_search.search(db,study[1])
            current=sessions[session]
            current.ids=result['trace']['ids']
            current.focus=None
            current.version=current.revision()
            return result
        if server.desktop:
            from . import network_search
            request=network_search.intent(text)
            if request:
                result=network_search.search(db,request)
                current=sessions[session]
                current.ids=result['trace']['ids']
                current.focus=result['subject']
                current.version=current.revision()
                return result
        trace={}
        cards=[]
        try:
            answer,subject=sessions[session].answer(text,trace=trace,related='auto',cards=cards)
        except conversation.AmbiguousPerson as error:
            if not server.desktop:
                raise
            from . import chat_route
            return dict(read=True,rows=[],answer=str(error),subject=None,trace=trace,
                        choices=[dict(chat_route.candidate(db,k),question=q) for k,q in error.questions.items()])
        if not server.desktop and any((e['kind'] in ('email_context','email_topic') or e.get('citation','').startswith(('chat:linkedin:','export:'))) for p in cards for e in p['entries']):
            for p in cards:
                p['entries']=[e for e in p['entries'] if e['kind'] not in ('email_context','email_topic') and not e.get('citation','').startswith(('chat:linkedin:','export:'))]
            answer=lookup.render(cards)
        rows=[dict(id=p['id'],name=p['name'],restricted=bool(p.get('status')),
                   entries=[dict(kind=e['kind'],value=e['value'],date=e['created'][:10],
                                 ref=lookup.citation(e),label=lookup.LABELS[e['kind']],**mobile.position_fields(e)) for e in p['entries']])
              for p in cards]
        if server.desktop and len(rows)==1:
            from . import ingest
            ingest.decorate(db,cards[0]['entries'],rows[0]['entries'])
        if len(rows)==1 and subject and text.lower().startswith(('tell me about ','who is ','what do i know about ')):
            for a,b,w,stamp in db.execute('SELECT * FROM active_friendships WHERE a=? OR b=? ORDER BY weight DESC',(subject,subject)):
                other=store.contact(db,b if a==subject else a)
                rows[0]['entries'].append(dict(kind='connection',value=other['name']+' ('+friendships.LEVELS[w-1].lower()+')',
                                               date=stamp[:10],ref='Confirmed by you',other=other['id'],level=friendships.LEVELS[w-1],stamp=stamp))
            if server.desktop:
                from . import social
                for (a,b),pair in social.current(db,subject).items():
                    other=store.contact(db,b if a==subject else a)
                    for kind in ('dating','friendship'):
                        if kind in pair:
                            rows[0]['entries'].append(dict(kind='pair_status',value=pair[kind]+' · '+other['name'],
                                status=pair[kind],statusTarget=other['id'],date=pair[kind+'Date'],ref='Confirmed by you'))
        result=dict(answer=answer,trace=trace,rows=rows,subject=subject)
        if server.desktop and subject and len(rows)==1:
            from . import chat_route
            result['identities']=[chat_route.candidate(db,subject)]
        return result
    if name=='process':
        return dict(results=inbox.drain(db))
    key=item.get('id')
    if type(key) is not int:
        raise ValueError('Select an item')
    if server.desktop and name=='change-detail':
        from . import profile_details
        return profile_details.change(db,key,item)
    if server.desktop and name=='detail':
        return insights.detail(db,key,item)
    if name=='remember':
        return insights.remember(db,key,item)
    if name=='check-work':
        return workplace.save(db,key,item)
    if name=='finish-reminder':
        if not db.execute("SELECT 1 FROM tasks WHERE id=? AND kind='remind'",(key,)).fetchone():
            raise ValueError('Select a reminder')
        store.finish(db,key)
    elif name=='retry':
        inbox.decide(db,key,True)
    elif name in ('accept','reject'):
        target=item.get('contact')
        if target is not None and type(target) is not int:
            raise ValueError('Select an existing contact')
        store.decide(db,key,name=='accept',link=target,confirm_new=item.get('new') is True)
    elif name=='attach':
        target=item.get('contact')
        if type(target) is not int:
            raise ValueError('Select a contact')
        images.review(db,key,target,store.contact(db,target)['name'])
    elif name=='reject-image':
        images.review(db,key,None,None)
    else:
        raise ValueError('Unknown action')
    return {}


class Handler(import_review.Handler):
    def do_GET(self):
        if not self.allowed():
            return self.reply(b'',status=404)
        route=self.path[len(self.server.prefix):]
        if not route:
            route='index.html'
        if route in ASSETS:
            return self.reply((WEB/route).read_bytes(),ASSETS[route])
        if route=='review':
            self.path=self.server.prefix
        with self.server.lock:
            if route=='qr' and self.server.desktop and self.server.phone.url and os.environ.get('ND_QR'):
                png=subprocess.run([os.environ['ND_QR'],'--qr'],input=self.server.phone.url.encode(),
                                   capture_output=True,timeout=10)
                return self.reply(png.stdout,'image/png',200 if png.returncode==0 else 500)
            if self.server.desktop and route.startswith('insights/') and route[9:].isdigit() and len(route)<20:
                from . import conversation_insights
                try:
                    insights=conversation_insights.timeline(self.server.db,int(route[9:]))
                except ValueError:
                    return self.reply(b'',status=404)
                return self.reply(json.dumps(insights).encode())
            if route.startswith('recap/') and self.server.desktop and route[6:].isdigit() and len(route)<17:
                from . import recaps
                return self.reply(json.dumps(recaps.profile(self.server.db,int(route[6:]))).encode())
            if self.server.desktop and route.startswith('archive/') and len(route)==72:
                from . import originals
                digest=route[8:]
                db=self.server.db
                if digest.isalnum() and db.execute('SELECT 1 FROM whatsapp_archives WHERE digest=?',(digest,)).fetchone():
                    path=originals.folder(db)/(digest+'.zip')
                    if path.is_file() and not path.is_symlink():
                        raw=path.read_bytes()
                        if hashlib.sha256(raw).hexdigest()==digest:
                            return self.reply(raw,'application/zip')
                return self.reply(b'',status=404)
            if self.server.desktop and route=='import-progress':
                from .export_progress import dashboard
                return self.reply(json.dumps(dashboard()).encode())
            if route=='state':
                db=self.server.db
                profiles=mobile.snapshot(db)
                network={}
                if self.server.desktop:
                    from . import photo_faces,chat_people,social
                    network['archives']=[dict(r) for r in db.execute(
                        'SELECT title,digest,created FROM whatsapp_archives ORDER BY created DESC')]
                    network['statuses']=list(social.current(db).values())
                    network['revisions']=social.revisions(db)
                    chat_people.decorate(db,profiles['people'])
                    people={p['id']:p for p in profiles['people']}
                    for pair in photo_faces.pairs(db):
                        a,b=pair['left'],pair['right']
                        for key,other in ((a,b),(b,a)):
                            people[key].setdefault('photos',[]).append(dict(id=other,count=pair['count'],evidence=photo_faces.evidence(pair),
                                    strength=photo_faces.strength(pair)))
                return self.reply(json.dumps(dict(profiles=profiles,network=network,queue=status(db),
                         gaps=mobile.gaps(profiles) if self.server.desktop else None,
                         cleanup=contact_cleanup.scan(db) if self.server.desktop else None,
                         faces=self.server.desktop and photo_faces.available(),
                         trial=self.server.trial,desktop=self.server.desktop)).encode())
            return super().do_GET()

    def do_POST(self):
        if (not self.allowed() or self.headers.get('Origin')!=self.server.origin):
            return self.reply(b'',status=403)
        route=self.path[len(self.server.prefix):]
        recap=False
        try:
            source=self.headers.get('X-Source')
            if route=='upload' and source in ('inspect-export','video-faces','photo-faces','outbox','sent-mail','chat-voice'):
                if (source in ('inspect-export','video-faces','photo-faces','sent-mail') and not self.server.desktop) or self.headers.get('Content-Type')!='application/octet-stream':
                    return self.reply(b'',status=403)
                remaining=int(self.headers.get('Content-Length','0'))
                if remaining<=0:
                    raise ValueError('Choose a nonempty file.')
                if source=='sent-mail' and remaining>2*1024**3:
                    raise ValueError('Choose a nonempty sent MBOX up to 2 GiB.')
                with tempfile.TemporaryDirectory() as folder:
                    path=Path(folder)/('mbox' if source=='sent-mail' else 'transfer')
                    with path.open('wb') as out:
                        while remaining:
                            chunk=self.rfile.read(min(remaining,1024**2))
                            if not chunk:
                                raise ValueError('The upload was interrupted. Choose the file again.')
                            out.write(chunk)
                            remaining-=len(chunk)
                    if source=='inspect-export':
                        from urllib.parse import unquote
                        from . import ingest
                        filename=Path(unquote(self.headers.get('X-Filename','export'))).name
                        if not filename.isprintable() or len(filename)>255:
                            raise ValueError('Check the export filename.')
                        result=ingest.preview(self.server,path,filename)
                        return self.reply(json.dumps(result).encode())
                    if source=='chat-voice':
                        return self.reply(json.dumps(transcribe_upload(path)).encode())
                    if source in ('photo-faces','video-faces'):
                        from . import photo_faces
                        result=(photo_faces.inspect(self.server,video=path) if source=='video-faces'
                                else photo_faces.inspect(self.server,path.read_bytes()))
                        return self.reply(json.dumps(result).encode())
                    if source=='outbox':
                        with self.server.lock:
                            result=mobile.receive(self.server.db,path)
                        return self.reply(json.dumps(result).encode())
                    from . import sent_mail
                    token=self.headers.get('X-Preview')
                    result=sent_mail.run(self.server.db,path,bool(token),confirmation=token,lock=self.server.lock)
                    return self.reply(json.dumps(result).encode())
            if route=='action' and self.headers.get('Content-Type')=='application/json':
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=65536:
                    raise ValueError('Invalid request size.')
                item=json.loads(self.rfile.read(size))
                if not isinstance(item,dict):
                    raise ValueError('Invalid action')
                if size>16384 and item.get('action') not in ('set-icon','interpret','save-export','attribute-paste','recap-paste'):
                    raise ValueError('Invalid request size.')
                if item.get('action')=='context-brief' and self.server.desktop:
                    from . import context_brief
                    return self.reply(json.dumps(context_brief.run(self.server,item)).encode())
                if item.get('action') in ('attribute-paste','recap-paste'):
                    if not self.server.desktop:
                        return self.reply(b'',status=403)
                    from . import pasted_chat
                    if item['action']=='attribute-paste':
                        if not isinstance(item.get('text'),str):
                            raise ValueError('Paste a conversation.')
                        result=pasted_chat.attribute(self.server.planner,item['text'])
                    else:
                        result=pasted_chat.recap(self.server,item.get('turns'),item.get('linkedin') is True)
                elif item.get('action')=='talking-point' and self.server.desktop:
                    from . import briefs
                    result=briefs.talking_point(self.server,item.get('id'))
                elif item.get('action')=='brief' and self.server.desktop and 'event' in item:
                    from . import event_context
                    event_context.index(self.server)
                    with self.server.lock:
                        result=action(self.server,item)
                elif item.get('action')=='interpret' and hasattr(self.server,'planner'):
                    from . import chat_route,event_context
                    result=chat_route.route(self.server,item)
                    event_context.prepare(self.server,item,result)
                elif item.get('action')=='ask' and hasattr(self.server,'planner'):
                    from . import query_model
                    question=item.get('question')
                    if not isinstance(question,str) or not 0<len(question)<=2000:
                        raise ValueError('Check the question')
                    # Model sees the question only. Never hold SQLite while generating.
                    plan=self.server.planner.plan(question)
                    item['question']=query_model.rewrite(question,plan)
                    if self.server.desktop and (plan and plan[0] in ('meeting','education') or
                                                'meet' in question.casefold()):
                        from . import event_context
                        event_context.index(self.server)
                    with self.server.lock:
                        if not plan and query_model.query_plan.compound(question):
                            from . import verified_search
                            result=verified_search.answer([], 'The local planner is unavailable. Try again or search one source at a time.')
                        else:
                            result=action(self.server,item,planned=plan)
                    trace=result['trace']
                    if plan:
                        trace['models'].append('Mistral Nemo')
                    trace['planner']=plan[0] if plan else 'unavailable'
                    trace['rewritten']=item['question']!=question
                else:
                    with self.server.lock:
                        result=action(self.server,item)
                return self.reply(json.dumps(result).encode())
            with self.server.lock:
                if route=='decision':
                    return super().do_POST()
                size=int(self.headers.get('Content-Length','0'))
                uploading=route=='upload'
                limit=MAX_UPLOAD if uploading else 16384
                if not 0<size<=limit:
                    raise ValueError('Request too large. Contacts up to 128 MiB.')
                if uploading and self.headers.get('Content-Type')=='application/octet-stream':
                    source=self.headers.get('X-Source','')
                    raw=self.rfile.read(size)
                    token=self.headers.get('X-Preview')
                    if source=='linkedin-context' and self.server.desktop:
                        result=linkedin_context.ingest(self.server.db,raw,token)
                    elif source=='whatsapp-batch' and self.server.desktop:
                        from urllib.parse import unquote
                        context=unquote(self.headers.get('X-Context','')).strip()
                        if len(context)>120 or (context and not context.isprintable()):
                            raise ValueError('Use a short context label.')
                        with tempfile.TemporaryDirectory() as folder:
                            path=Path(folder)/'chat.zip'
                            path.write_bytes(raw)
                            from . import chat_model, deep_chat
                            model=self.headers.get('X-Chat-Model')
                            recap=model!='off'
                            suggestions=chat_model.analyse([path]) if model=='gemma' else None
                            deep=deep_chat.scan(path) if model=='mistral' else None
                            result=whatsapp.stage_batch(self.server.db,[path],context,proposals=suggestions,deep=deep)
                    elif source.startswith('whatsapp'):
                        if not self.server.desktop:
                            return self.reply(b'',status=403)
                        target=int(source.partition('-')[2] or 0)
                        result=whatsapp.ingest(self.server.db,raw,target,token)
                        recap=bool(target and token)
                    else:
                        result=upload(self.server.db,raw,source,token)
                    if self.server.desktop and (source=='whatsapp-batch' or (source.startswith('whatsapp-') and token)):
                        from . import originals
                        try:
                            originals.retain(self.server.db,raw)
                        except OSError:
                            result['archive_failed']=1
                else:
                    return self.reply(b'',status=404)
            if recap:
                from . import recaps
                result.update(recaps.automatic(self.server.db,self.server.lock,raw))
            self.reply(json.dumps(result).encode())
        except (ValueError,sqlite3.Error,subprocess.SubprocessError,OSError,KeyError) as exc:
            self.reply(json.dumps(dict(error=str(exc))).encode(),status=409)


def prefix(path,device):
    token=path.with_name(path.name+'.'+device+'.key')
    if not token.exists():
        with token.open('x') as out:
            os.chmod(token,0o600)
            out.write(secrets.token_urlsafe(24))
    key=token.read_text().strip()
    if len(key)!=32 or not all(ch.isalnum() or ch in '_-' for ch in key):
        raise ValueError('Invalid workspace key')
    return '/nd-'+key+'/'


def serve(db,path,port,trial=False):
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
        with db:
            db.execute('BEGIN IMMEDIATE')
            importer.reconcile(db)
        server.origin='http://127.0.0.1:'+str(server.server_port)
        server.address=server.origin[7:]
        server.db,server.trial,server.desktop=db,trial,True
        server.policy=POLICY
        server.sessions=OrderedDict()
        server.lock=threading.RLock()
        server.prefix=prefix(path,'desktop')
        server.phone_prefix=prefix(path,'phone')
        from .query_model import Planner
        server.planner=Planner()
        server.captures=OrderedDict()
        server.photo_drafts=OrderedDict()
        server.import_drafts=OrderedDict()
        server.phone=phone_link.PhoneLink()
        print(server.origin+server.prefix,flush=True)
        try:
            server.serve_forever()
        finally:
            server.phone.stop()
            server.planner.close()


def exit_server():
    raise SystemExit(0)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',type=Path,default=Path.home()/'.the-networker'/'notes.sqlite3')
    parser.add_argument('--ledger',choices=('auto','live','review'),default='auto')
    parser.add_argument('--port',type=int,default=18765)
    args=parser.parse_args()
    os.umask(0o077)
    args.db.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    saved=args.db.with_name(args.db.name+'.review.sqlite3')
    signal.signal(signal.SIGTERM,lambda *_:exit_server())
    trial=args.ledger=='review' or (args.ledger=='auto' and saved.exists() and not args.db.exists())
    path=saved if trial else args.db
    with closing(store.connect(path,check_same_thread=False)) as db:
        serve(db,path,args.port,trial)
