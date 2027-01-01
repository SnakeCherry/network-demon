"""Desktop-only, on-demand search of digest-verified local exports."""
import hashlib
import os
from pathlib import Path
import re
import tempfile
from . import contact_rules, whatsapp

SOURCE=contact_rules.DEFAULT.parent.parent/'imports'/'Messages'


def folder(db):
    path=db.execute('PRAGMA database_list').fetchone()[2]
    return Path(path+'.whatsapp') if path else None


def archives(db,wanted):
    """Only yield ZIPs that match an import in this ledger, regardless of filename."""
    remaining=set(wanted)
    for root in (folder(db),SOURCE):
        if not root or not remaining:
            continue
        for p in root.glob('*.zip'):
            try:
                if p.is_symlink() or not p.is_file() or p.stat().st_size>128*1024*1024:
                    continue
                raw=p.read_bytes()
            except OSError:
                continue
            digest=hashlib.sha256(raw).hexdigest()
            if digest in remaining:
                remaining.remove(digest)
                yield digest,raw
                if not remaining:
                    return


def retain(db,raw):
    digest=hashlib.sha256(raw).hexdigest()
    root=folder(db)
    if not root or not db.execute("""SELECT 1 FROM contact_imports WHERE source='whatsapp'
        AND state IN ('attached','pending') AND digest=?""",(digest,)).fetchone():
        return
    if next(archives(db,[digest]),None):
        return
    save_archive(root,raw,digest)


def save_archive(root,raw,digest):
    root.mkdir(mode=0o700,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as tmp:
        try:
            tmp.write(raw)
            tmp.flush()
            os.replace(tmp.name,root/(digest+'.zip'))
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def messages(db,people):
    receipts={r['digest']:(r['id'],r['contact']) for r in db.execute(
        "SELECT id,contact,digest FROM contact_imports WHERE source='whatsapp' AND state='attached'")
        if r['contact'] in people}
    for digest,raw in archives(db,receipts):
        receipt,key=receipts[digest]
        outgoing=[]
        try:
            _,incoming=whatsapp.parse(raw,allow_sparse=True,outgoing=outgoing,full_text=True)
        except (ValueError,RuntimeError,OSError):
            continue
        receipts.pop(digest)
        for sent,turns in ((False,incoming),(True,outgoing)):
            for day,line,body in turns:
                if not re.fullmatch(r'<[^>]+>',body.strip()):
                    yield key,receipt,day,line,sent,body
    if receipts:
        yield None,len(receipts),None,None,None,None
