"""Local ingestion of completed WhatsApp Web downloads."""
from collections import Counter
from contextlib import closing
import hashlib
import io
import os
from pathlib import Path
import sqlite3
import tempfile
import zipfile

from . import originals,store,whatsapp

LIVE=Path.home()/'.the-networker'/'notes.sqlite3'
MAX_ZIP=64*1024*1024


def describe(raw):
    """Ignore ZIP timestamps and regenerated Markdown when comparing chat content."""
    try:
        title,text=whatsapp.transcript(raw)
    except ValueError:
        # Some exports provide only a transcript. Never guess who sent which side.
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            files=[f for f in archive.infolist() if f.filename.lower().endswith('.txt')]
            if len(files)!=1 or files[0].file_size>32*1024*1024:
                raise ValueError('Unsupported archive')
            text=archive.read(files[0]).decode('utf-8-sig')
            title=Path(files[0].filename).stem
        if not any(whatsapp.LINE.fullmatch(s.lstrip('\u200e').replace('\u202f',' ')) for s in text.splitlines()):
            raise ValueError('No WhatsApp timestamp')
    if not title or not text.strip():
        raise ValueError('Missing chat title or transcript')
    content=title+'\0'+text.replace('\r\n','\n').rstrip('\n')
    return title,hashlib.sha256(content.encode()).hexdigest()


def ingest(db,paths):
    root=originals.folder(db)
    counts=Counter()
    known={r[0] for r in db.execute("SELECT digest FROM contact_imports WHERE source='whatsapp'")}
    seen={r[0] for r in db.execute('SELECT fingerprint FROM whatsapp_archives')}
    errors=(OSError,ValueError,zipfile.BadZipFile,RuntimeError,EOFError)
    available=set()
    for original,raw in originals.archives(db,known):
        available.add(original)
        try:
            seen.add(describe(raw)[1])
        except errors:
            continue
    with tempfile.TemporaryDirectory() as temp:
        staged=Path(temp)/'chat.zip'
        for path in paths:
            try:
                if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_ZIP:
                    raise ValueError('Invalid file or too large')
                raw=path.read_bytes()
                digest=hashlib.sha256(raw).hexdigest()
                if digest in known:
                    if digest not in available:
                        originals.retain(db,raw)
                        available.add(digest)
                    counts['duplicates']+=1
                    continue
                title,fingerprint=describe(raw)
                if fingerprint in seen:
                    counts['duplicates']+=1
                    continue
                try:
                    whatsapp.parse(raw,outgoing=[])
                except ValueError:
                    # Unverified authors, groups and sparse chats stay separate from profiles.
                    originals.save_archive(root,raw,digest)
                    with db:
                        inserted=db.execute('INSERT OR IGNORE INTO whatsapp_archives(fingerprint,digest,title) VALUES(?,?,?)',
                                            (fingerprint,digest,title))
                    counts['archived' if inserted.rowcount else 'duplicates']+=1
                else:
                    staged.write_bytes(raw)
                    result=whatsapp.stage_batch(db,[staged],'')
                    originals.save_archive(root,raw,digest)
                    counts['duplicates']+=result.get('repeated',0)
                    for key in ('linked','pending'):
                        counts[key]+=result.get(key,0)
                seen.add(fingerprint)
            except errors+(sqlite3.Error,) as exc:
                counts['failed']+=1
                print(f'Could not import {path.stem[:10]} ({type(exc).__name__}).')
    return counts


def run(paths,ledger=LIVE):
    if not paths:
        print('No completed WhatsApp exports to import.')
        return
    os.umask(0o077)
    ledger.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    print(f'Importing {len(paths)} chat exports into The Networker · Live contacts…',flush=True)
    with closing(store.connect(ledger)) as db:
        counts=ingest(db,paths)
    check_storage(paths,ledger)
    print(f"{counts['linked']} linked, {counts['pending']} awaiting matching in Review, "
          f"{counts['archived']} archived separately, {counts['duplicates']} duplicates skipped, "
          f"{counts['failed']} failed.")
    if counts['failed']:
        raise RuntimeError('Some ZIPs could not be imported. Retry with --import-only.')


def check_storage(paths,ledger=LIVE):
    """Only report exact copies in the ledger-owned archive, never the download itself."""
    root=Path(str(ledger)+'.whatsapp')
    safe=0
    for path in paths:
        try:
            if path.is_symlink() or path.stat().st_size>MAX_ZIP:
                raise ValueError
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            copy=root/(digest+'.zip')
            if copy.is_symlink() or copy.samefile(path) or hashlib.sha256(copy.read_bytes()).hexdigest()!=digest:
                raise ValueError
            with zipfile.ZipFile(copy) as archive:
                if archive.testzip():
                    raise ValueError
            safe+=1
            print('Verified internal copy · '+path.name)
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):
            print('Keep download · '+path.name)
    print(f'{safe} of {len(paths)} downloads have identical verified internal copies. Nothing deleted.')
    return safe
