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


def inspect(server,raw):
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise ValueError('Install the local photo recognition dependencies.')
    digest=hashlib.sha256(raw).hexdigest()
    with LOCK:
        try:
            faces=extract(raw)
            if not faces:
                return dict(faces=[])
            with server.lock:
                db=server.db
                if db.execute('SELECT 1 FROM photo_events WHERE digest=?',(digest,)).fetchone():
                    raise ValueError('This photo is already saved.')
                photos=list(references(db))
                gallery=[(key,np.frombuffer(data,dtype='<f4')) for key,data in db.execute("""
                    SELECT f.contact,f.vector FROM face_samples f JOIN active_contacts a ON a.id=f.contact
                    JOIN event_members m ON m.event=f.event AND m.contact=f.contact""") if len(data)==512]
            for key,_,payload in photos:
                try:
                    result=extract(payload,True)
                except (ValueError,cv2.error):
                    continue
                if result:
                    gallery.append((key,result[0][0]))
            suggestions=[suggest(vec,gallery) for vec,_ in faces]
        except cv2.error:
            raise ValueError('Could not analyse this image. Try a smaller JPEG, PNG or HEIC.')
    token=secrets.token_hex(16)
    with server.lock:
        drafts=server.photo_drafts
        drafts[token]=(time.monotonic(),digest,[v.astype('<f4').tobytes() for v,_ in faces])
        while len(drafts)>12:
            drafts.popitem(last=False)
    return dict(token=token,references=len(set(k for k,_ in gallery)),
                faces=[dict(jpeg=thumb,contact=k if k and suggestions.count(k)==1 else None)
                       for (_,thumb),k in zip(faces,suggestions)])


def save(server,item):
    token=item.get('token')
    draft=server.photo_drafts.get(token) if isinstance(token,str) else None
    if not draft or time.monotonic()-draft[0]>1800:
        raise ValueError('This photo review expired. Attach it again.')
    _,digest,vectors=draft
    tags=item.get('tags')
    if not isinstance(tags,list) or len(tags)!=len(vectors):
        raise ValueError('Check the selected faces.')
    db=server.db
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM photo_events WHERE digest=?',(digest,)).fetchone():
            raise ValueError('This photo is already saved.')
        chosen={}
        for tag,vector in zip(tags,vectors):
            if tag is None:
                continue
            if not isinstance(tag,dict) or type(tag.get('id'))!=int:
                raise ValueError('Choose a saved contact.')
            key=tag['id']
            if key in chosen or store.contact(db,key)['name']!=tag.get('name'):
                raise ValueError('Check for duplicate or changed contacts.')
            chosen[key]=vector
        if not chosen:
            raise ValueError('Identify at least one person.')
        label='Appeared together in a photo' if len(chosen)>1 else 'Identified in a photo'
        event=db.execute("INSERT INTO shared_events(value,quote,speaker) VALUES(?, ?,0)",
                         (label,'Photo tags confirmed by you')).lastrowid
        db.execute('INSERT INTO photo_events VALUES(?,?)',(event,digest))
        for key,vector in chosen.items():
            db.execute('INSERT INTO event_members VALUES(?,?)',(event,key))
            if item.get('remember') is True:
                db.execute('INSERT INTO face_samples VALUES(?,?,?)',(event,key,vector))
            identity.invalidate(db,(key,key))
    del server.photo_drafts[token]
    return dict(event=event,count=len(chosen))


def connection_strength(count):
    # Each distinct photo adds less evidence. Stay below a confirmed acquaintance (1).
    return count / (count + 1)


def pairs(db,focus=None):
    return [dict(left=a,right=b,count=n) for a,b,n in db.execute("""
        SELECT a.contact,b.contact,count(*) FROM photo_events p
        JOIN event_members a ON a.event=p.event JOIN event_members b ON b.event=p.event AND a.contact<b.contact
        JOIN active_contacts x ON x.id=a.contact JOIN active_contacts y ON y.id=b.contact
        WHERE ? IS NULL OR a.contact=? OR b.contact=? GROUP BY a.contact,b.contact ORDER BY 3 DESC,1,2""",
        (focus,focus,focus))]
