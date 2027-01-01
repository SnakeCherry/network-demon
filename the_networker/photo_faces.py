"""Local YuNet detection and SFace matching. A proposed identity is never an edge."""
import base64
import hashlib
from importlib.util import find_spec
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
import secrets
import threading
import time
from . import image_input,store,identity

WEIGHTS={
 'face_detection_yunet_2023mar':'8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4',
 'face_recognition_sface_2021dec':'0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79'}
ROOT=Path(__file__).resolve().parents[1]
MODELS=ROOT/'face-models' if (ROOT/'face-models').is_dir() else ROOT/'runs'/'face-models'
LOCK=threading.Lock()


def available():
    return find_spec('cv2') is not None and all((MODELS/(stem+'.onnx')).is_file() for stem in WEIGHTS)


@lru_cache(maxsize=1)
def load():
    import cv2
    paths=[]
    for stem,digest in WEIGHTS.items():
        path=MODELS/(stem+'.onnx')
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Install the verified face models before matching photos.')
        paths.append(str(path))
    return cv2.FaceDetectorYN.create(paths[0],'',(320,320),0.82),cv2.FaceRecognizerSF.create(paths[1],'')


def extract(raw,reference=False):
    import cv2
    import numpy as np
    raw=image_input.readable(raw)
    if not raw.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')):
        raise ValueError('Choose a JPEG, PNG or HEIC photo.')
    img=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError('Could not read the image.')
    return detect(img,reference)


def detect(img,reference=False):
    import cv2
    import numpy as np
    h,w=img.shape[:2]
    scale=min(1920/max(h,w),max(1,480/max(h,w)))
    if scale!=1:
        img=cv2.resize(img,(max(1,round(w*scale)),max(1,round(h*scale))))
    h,w=img.shape[:2]
    detector,recognizer=load()
    detector.setInputSize((w,h))
    _,boxes=detector.detect(img)
    if boxes is None or (reference and len(boxes)!=1):
        return []
    if len(boxes)>60:
        raise ValueError('Crop the group to 60 faces or fewer.')
    found=[]
    for box in sorted(boxes,key=lambda b:b[0]):
        x,y,width,height=map(int,box[:4])
        if min(width,height)<25 or x+width<=0 or y+height<=0:
            continue
        aligned=recognizer.alignCrop(img,box)
        feature=recognizer.feature(aligned).reshape(-1)
        feature=feature/max(float(np.linalg.norm(feature)),1e-8)
        pad=max(width,height)//3
        crop=img[max(0,y-pad):y+height+pad,max(0,x-pad):x+width+pad]
        if not crop.size:
            continue
        preview=cv2.resize(crop,(120,120))
        found.append((feature,base64.b64encode(cv2.imencode('.jpg',preview)[1]).decode()))
    return found


def references(db):
    return db.execute("""SELECT DISTINCT i.contact,p.digest,p.payload FROM import_photos p
        JOIN import_photo_links l ON l.digest=p.digest JOIN contact_imports i ON i.id=l.receipt
        JOIN active_contacts a ON a.id=i.contact WHERE i.state='attached'""")


def suggest(vector,gallery):
    scores={}
    for key,ref in gallery:
        scores[key]=max(scores.get(key,-1),float(vector@ref))
    ranked=sorted(scores,key=scores.get,reverse=True)
    if not ranked or scores[ranked[0]]<0.50:
        return None
    if len(ranked)>1 and scores[ranked[0]]-scores[ranked[1]]<0.08:
        return None
    return ranked[0]


def inspect(server,raw=None,*,video=None):
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise ValueError('Install the local photo recognition dependencies.')
    sightings=None
    sampled=0
    if video is not None:
        with video.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
    else:
        digest=hashlib.sha256(raw).hexdigest()
    with LOCK:
        try:
            with server.lock:
                db=server.db
                if db.execute('SELECT 1 FROM photo_events WHERE digest=?',(digest,)).fetchone():
                    raise ValueError('This file is already saved.')
                photos=list(references(db))
                gallery=[(key,np.frombuffer(data,dtype='<f4')) for key,data in db.execute("""
                    SELECT f.contact,f.vector FROM face_samples f JOIN active_contacts a ON a.id=f.contact
                    JOIN event_members m ON m.event=f.event AND m.contact=f.contact""") if len(data)==512]
            if video is not None:
                from .video_faces import analyse
                groups,sampled=analyse(video)
                faces=[(v,t) for v,t,_ in groups]
                sightings=[s for _,_,s in groups]
            else:
                faces=extract(raw)
            if not faces:
                return dict(faces=[],sampled=sampled)
            # Reuse reference descriptors across a batch, keeping only current references.
            cache=getattr(server,'reference_vectors',{})
            server.reference_vectors={}
            for key,photo_digest,payload in photos:
                try:
                    if photo_digest in cache:
                        vector=cache[photo_digest]
                    else:
                        result=extract(payload,True)
                        vector=result[0][0] if result else None
                    server.reference_vectors[photo_digest]=vector
                except (ValueError,cv2.error):
                    continue
                if vector is not None:
                    gallery.append((key,vector))
            suggestions=[suggest(vec,gallery) for vec,_ in faces]
        except cv2.error:
            if video is not None:
                raise ValueError('Could not analyse a video frame.') from None
            raise ValueError('Could not analyse this image. Try a smaller JPEG, PNG or HEIC.')
    token=secrets.token_hex(16)
    with server.lock:
        drafts=server.photo_drafts
        drafts[token]=(time.monotonic(),digest,[v.astype('<f4').tobytes() for v,_ in faces],sightings,[thumb for _,thumb in faces] if not sightings else [])
        while len(drafts)>12:
            drafts.popitem(last=False)
    return dict(token=token,sampled=sampled,references=len(set(k for k,_ in gallery)),
                faces=[dict(jpeg=thumb,appearances=len(sightings[i]) if sightings else 1,contact=k if k and suggestions.count(k)==1 else None)
                       for i,((_,thumb),k) in enumerate(zip(faces,suggestions))])


def save(server,item):
    token=item.get('token')
    draft=server.photo_drafts.get(token) if isinstance(token,str) else None
    if not draft or time.monotonic()-draft[0]>1800:
        raise ValueError('This review expired. Attach it again.')
    _,digest,vectors,*extra=draft
    sightings=extra[0] if extra else None
    tags=item.get('tags')
    if not isinstance(tags,list) or len(tags)!=len(vectors):
        raise ValueError('Check the selected faces.')
    db=server.db
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM photo_events WHERE digest=?',(digest,)).fetchone():
            raise ValueError('This file is already saved.')
        chosen={}
        seen={}
        for index,(tag,vector) in enumerate(zip(tags,vectors)):
            if tag is None:
                continue
            if not isinstance(tag,dict) or type(tag.get('id'))!=int:
                raise ValueError('Choose a saved contact.')
            key=tag['id']
            if sightings:
                frames=seen.setdefault(key,set())
                if frames & sightings[index]:
                    raise ValueError('Two faces in the same frame have the same name. Check the tags.')
                frames.update(sightings[index])
            if (not sightings and key in chosen) or store.contact(db,key)['name']!=tag.get('name'):
                raise ValueError('Check for duplicate or changed contacts.')
            chosen[key]=vector
            if not sightings and len(extra)>1 and extra[1] and item.get('useIcons') is True:
                from . import contact_icons
                if not contact_icons.current(db,key):
                    contact_icons.put(db,key,extra[1][index])
        if not chosen:
            raise ValueError('Identify at least one person.')
        label='Appeared together in a photo' if len(chosen)>1 else 'Identified in a photo'
        if sightings:
            label='Identified in a video'
        event=db.execute("INSERT INTO shared_events(value,quote,speaker) VALUES(?, ?,0)",
                         (label,'Video tags confirmed by you' if sightings else 'Photo tags confirmed by you')).lastrowid
        db.execute('INSERT INTO photo_events VALUES(?,?)',(event,digest))
        for key,vector in chosen.items():
            db.execute('INSERT INTO event_members VALUES(?,?)',(event,key))
            if sightings:
                db.executemany('INSERT INTO video_sightings VALUES(?,?,?)',((event,key,n) for n in seen[key]))
            if item.get('remember') is True:
                db.execute('INSERT INTO face_samples VALUES(?,?,?)',(event,key,vector))
            identity.invalidate(db,(key,key))
    del server.photo_drafts[token]
    pairs=len(chosen)*(len(chosen)-1)//2
    return dict(event=event,count=len(chosen),pairs=pairs)


def connection_strength(count):
    # Each distinct file adds less evidence. Stay below a confirmed acquaintance (1).
    return count / (count + 1)


def strength(pair):
    # One shared clip counts once. Separate shots carry half the evidence.
    separate=pair.get('videos',0)-pair.get('overlap',0)
    return connection_strength(pair['count']-0.5*separate)


def evidence(pair):
    videos=pair.get('videos',0)
    photos=pair['count']-videos
    overlap=pair.get('overlap',0)
    label=' and '.join(f"{n} shared {kind}"+('s' if n!=1 else '')
                       for n,kind in [(photos,'photo'),(videos,'video')] if n)
    if videos:
        label+=f" · Same frame in {overlap}" if overlap else " · Separate sampled frames"
    return label


def pairs(db,focus=None):
    return [dict(left=a,right=b,count=n,**({'videos':v,'overlap':o} if v else {}))
            for a,b,n,v,o in db.execute("""
        SELECT a.contact,b.contact,count(*),
          sum(EXISTS(SELECT 1 FROM video_sightings WHERE event=p.event)),
          sum(EXISTS(SELECT 1 FROM video_sightings x JOIN video_sightings y
                     ON x.event=y.event AND x.frame=y.frame
                     WHERE x.event=p.event AND x.contact=a.contact AND y.contact=b.contact))
        FROM photo_events p JOIN event_members a ON a.event=p.event
        JOIN event_members b ON b.event=p.event AND a.contact<b.contact
        JOIN active_contacts x ON x.id=a.contact JOIN active_contacts y ON y.id=b.contact
        WHERE ? IS NULL OR a.contact=? OR b.contact=?
        GROUP BY a.contact,b.contact ORDER BY 3 DESC,5 DESC,1,2""",(focus,focus,focus))]
