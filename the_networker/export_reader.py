"""Inspect local export contents without extracting archive paths or executing markup."""
import csv
import io
import json
import re
import zipfile
from pathlib import Path

MAX_TEXT=32*1024**2


def records(value):
    if isinstance(value,list):
        return value
    if isinstance(value,dict):
        for field in ('messages','events','items','records','contacts','data'):
            if isinstance(value.get(field),list):
                return value[field]
        return [value]
    raise ValueError('Expected a JSON object or an array of records.')


def read_text(text):
    text=text.lstrip('\ufeff').strip()
    if not text or '\0' in text:
        raise ValueError('Choose a readable export.')
    if text.upper().startswith('BEGIN:VCARD'):
        return [('samsung' if 'SAMSUNG' in text.upper() else 'apple','vCard contacts')],[]
    if text.startswith('BEGIN:VCALENDAR'):
        unfolded=re.sub(r'\r?\n[ \t]','',text)
        events=re.findall('BEGIN:VEVENT(.*?)END:VEVENT',unfolded,re.S)
        return [],[('Calendar',[re.sub(r'(?m)^(?!SUMMARY|ATTENDEE|ORGANIZER|DTSTART|STATUS|LOCATION|DESCRIPTION).*$', '',e).strip() for e in events])]
    if text.startswith(('{','[')):
        try:
            data=json.loads(text)
        except json.JSONDecodeError:
            if not text.startswith('['):
                data=[json.loads(line) for line in text.splitlines() if line.strip()]
            else:
                data=None
        if data is not None:
            rows=records(data)
            label='JSON'
            if isinstance(data,dict) and 'participants' in data and 'messages' in data:
                label='Meta messages'
            elif isinstance(data,dict) and 'guild' in data and 'channel' in data:
                label='Discord'
            return [],[(label,rows)]
    if re.search(r'(?im)^"?first name"?,.*last name.*connected on',text):
        return [('linkedin','LinkedIn connections')],[]
    header=text.partition('\n')[0].lower()
    if ',' in header and re.search(r'(?:e-mail|email|phone) \d+ - value',header) and 'name' in header:
        return [('google','Google Contacts')],[]
    if re.search(r'(?im)^\[?\d+/\d+/\d+, ',text):
        return [],[('Chat transcript',text.splitlines())]
    if ',' in header and len(text.splitlines())>1:
        reader=csv.DictReader(io.StringIO(text))
        fields=reader.fieldnames or []
        if len(set(fields))==len(fields) and len(fields)>1:
            rows=list(reader)
            if rows and all(None not in r and None not in r.values() for r in rows):
                return [],[('LinkedIn messages' if 'CONVERSATION ID' in fields else 'CSV',rows)]
    return [],[('Text',text.splitlines())]


def inspect(path):
    with path.open('rb') as stream:
        head=stream.read(256)
    if re.match(rb'From [^\n]+\n[\w-]+:',head):
        return [('sent-mail','MBOX · sent mail only')],[]
    if head.startswith(b'PK'):
        try:
            with zipfile.ZipFile(path) as z:
                files=[f for f in z.infolist() if not f.is_dir() and '__MACOSX/' not in f.filename]
                names={Path(f.filename).name.lower() for f in files}
                native=[]
                if 'connections.csv' in names:
                    native.append(('linkedin','LinkedIn connections'))
                if {'messages.csv','invitations.csv'}<=names:
                    native.append(('linkedin-context','LinkedIn topics and invitations'))
                if native:
                    return native,[]
                if sum(n.endswith('.txt') for n in names)==1 and sum(n.endswith('.md') for n in names)==1:
                    return [('whatsapp','WhatsApp chat')],[]
                parts=[f for f in files if f.filename.lower().endswith(('.json','.txt','.ics','.csv'))]
                if not parts or sum(f.file_size for f in parts)>MAX_TEXT:
                    raise ValueError('Choose individual message or calendar exports up to 32 MiB.')
                groups=[]
                for f in parts:
                    sources,rows=read_text(z.read(f).decode('utf-8-sig'))
                    if sources:
                        raise ValueError('Drop the individual contact file into Chat.')
                    groups.extend((label+' · '+Path(f.filename).name,items) for label,items in rows)
                return [],groups
        except (zipfile.BadZipFile,RuntimeError,NotImplementedError) as exc:
            raise ValueError('Choose a valid unencrypted ZIP.') from exc
    if path.stat().st_size>128*1024**2:
        raise ValueError('Choose a smaller export or split it into files.')
    return read_text(path.read_text(encoding='utf-8-sig'))


def batches(groups):
    for label,rows in groups:
        batch={}
        size=0
        thread=None
        for n,row in enumerate(rows,1):
            line=row if isinstance(row,str) else json.dumps(row,ensure_ascii=False)
            line=' '.join(line.split())
            if not line or (label.startswith('Calendar') and re.search(r'\bSTATUS:CANCELLED\b',line,re.I)):
                continue
            if len(line)>6000:
                raise ValueError('A record is too long. Split it into smaller records.')
            current=row.get('CONVERSATION ID') if isinstance(row,dict) else None
            if batch and (current!=thread or size+len(line)>6000 or len(batch)>=60):
                yield label,batch
                batch={}
                size=0
            thread=current
            batch[n]=line
            size+=len(line)
        if batch:
            yield label,batch
