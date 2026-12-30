"""Offline readers for selected contact fields. Never fetch remote resources."""
import base64
import csv
import io
import quopri
import re
import unicodedata


def clean(value):
    value = ' '.join(unicodedata.normalize('NFC', value).split())
    if len(value) > 240 or any(unicodedata.category(c) in ('Cc','Cs') for c in value):
        raise ValueError('invalid or oversized field')
    return value


def normalize(kind, value):
    value = clean(value)
    if kind == 'phone':
        value = re.sub(r'^tel:', '', value, flags=re.I)
        if re.fullmatch(r'[+()0-9 .-]+', value):
            value = re.sub(r'^\+44 *\(0\)', '+44', value)
            value = re.sub(r'[(). -]', '', value)
            if value.startswith('00'):
                value = '+' + value[2:]
    if kind == 'email':
        value = re.sub(r'^mailto:', '', value, flags=re.I).casefold()
    return value


def record(name, fields):
    name = clean(name)
    if not name:
        raise ValueError('missing person name')
    facts = {(kind, normalize(kind, value)) for kind,value in fields if value.strip()}
    return dict(name=name, facts=sorted((k,v) for k,v in facts if v))


def spreadsheet(text, source):
    rows = csv.reader(io.StringIO(text, newline=''), strict=True)
    linkedin = source == 'linkedin'
    for row in rows:
        header = [v.strip().casefold() for v in row]
        if linkedin and {'first name','last name','connected on'} <= set(header):
            break
        if not linkedin and {'name','given name','first name'} & set(header):
            break
        if not linkedin and any(header):
            raise ValueError('Expected Google Contacts CSV header')
    else:
        raise ValueError('No supported CSV header')
    if len(set(filter(None, header))) != len(list(filter(None, header))):
        raise ValueError('Duplicate CSV columns')
    columns = {'company':'affiliation', 'position':'role', 'email address':'email',
               'url':'website', 'connected on':'connected_on'} if linkedin else {
               'organization name':'affiliation','organization title':'role'}
    for row in rows:
        if not any(row):
            continue
        if len(row) != len(header):
            yield rows.line_num, None, 'unexpected column count'
            continue
        values = dict(zip(header,row))
        name = '' if linkedin else values.get('name','').strip()
        name = name or ' '.join(values.get(k,'') for k in
                                ('first name','given name','middle name','additional name','last name','family name'))
        facts = []
        for key,value in values.items():
            kind = columns.get(key)
            if not linkedin:
                match = re.fullmatch(r'(e-?mail|phone|website) \d+ - value', key)
                if match:
                    kind = match[1].replace('-','')
                elif re.fullmatch(r'organization \d+ - (name|title)', key):
                    kind = 'role' if key.endswith('title') else 'affiliation'
            if kind:
                facts.extend((kind,v) for v in value.split(' ::: '))
        try:
            item = record(name,facts)
            if not linkedin:
                # Preserve numbered pairs. Never infer that the first title belongs
                # to the first company after record() has sorted/deduplicated them.
                item['positions'] = []
                for key,org in values.items():
                    if not re.fullmatch(r'organization (?:\d+ - )?name',key):
                        continue
                    title = values.get(key[:-4]+'title','')
                    if org.strip() and title.strip() and ' ::: ' not in org+title:
                        item['positions'].append([clean(org),clean(title)])
            yield rows.line_num, item, None
        except ValueError as exc:
            yield rows.line_num, None, str(exc)


def unescape(value):
    return re.sub(r'\\([nN,;\\])', lambda m:' ' if m[1] in 'nN' else m[1], value)


def card(lines):
    names, fallback, facts = [], '', []
    notes, photos = [], []
    for line in lines:
        head, sep, raw = bytes(line).partition(b':')
        key = head.split(b';')[0].split(b'.')[-1].upper()
        kinds = {b'EMAIL':'email', b'TEL':'phone', b'ORG':'affiliation', b'TITLE':'role',
                 b'ROLE':'role', b'URL':'website'}
        if key == b'PHOTO':
            if b'ENCODING=B' in head.upper() and len(raw)<=22_000_000:
                try:
                    photo = base64.b64decode(b''.join(raw.split()),validate=True)
                except ValueError:
                    continue
                if photo.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')):
                    photos.append(photo)
            continue
        if key not in kinds and key not in (b'N',b'FN',b'NOTE'):
            continue
        if not sep:
            raise ValueError('invalid vCard property')
        params = head.upper().replace(b'"',b'')
        if b'QUOTED-PRINTABLE' in params:
            raw = quopri.decodestring(raw)
        elif b'ENCODING=' in params and b'ENCODING=8BIT' not in params:
            raise ValueError('unsupported field encoding')
        charset = re.search(rb';CHARSET=([^;]+)',params)
        codec = charset[1] if charset else b'UTF-8'
        if codec not in (b'UTF-8',b'UTF8',b'ISO-8859-1',b'WINDOWS-1252',b'US-ASCII'):
            raise ValueError('unsupported character set')
        value = raw.decode(codec.decode('ascii'))
        if key == b'NOTE':
            notes.append(unescape(re.sub(r'\\[nN]', '\n', value)).strip())
        elif key == b'FN':
            names.append(unescape(value))
        elif key == b'N':
            parts = re.split(r'(?<!\\);',value)+['']*5
            fallback = ' '.join(unescape(parts[i]) for i in (1,2,0))
        else:
            if key == b'ORG':
                value = re.split(r'(?<!\\);',value)[0]
            facts.append((kinds[key],unescape(value)))
    if len(set(names)) > 1:
        raise ValueError('multiple formatted names')
    name = next(filter(str.strip,names),fallback)
    result = record(name,facts) if name.strip() else None
    if result is None:
        if not any(k in ('phone','email') and v.strip() for k,v in facts):
            raise ValueError('missing person name')
        result = record('Unnamed',facts)
        result['unnamed'] = True
    if notes:
        result['notes'] = notes
    if photos:
        result['photos'] = photos
    return result


def cards(raw, *, recover=False):
    lines = None
    for number,line in enumerate(raw.removeprefix(b'\xef\xbb\xbf').splitlines(),1):
        if line.upper()==b'BEGIN:VCARD':
            if lines is not None:
                raise ValueError('Unclosed vCard')
            start, lines = number, []
        elif line.upper()==b'END:VCARD' and lines is not None:
            try:
                result = card(lines)
                if result.get('unnamed') and not recover:
                    raise ValueError('missing person name')
                yield start, result, None
            except UnicodeError:
                yield start, None, 'invalid character encoding'
            except ValueError as exc:
                yield start, None, str(exc)
            lines = None
        elif lines is None:
            if line.strip():
                raise ValueError('Expected vCard export')
        elif lines and lines[-1].endswith(b'=') and b'QUOTED-PRINTABLE' in lines[-1].split(b':',1)[0].upper():
            lines[-1] = lines[-1][:-1]+line.lstrip()
        elif lines and line.startswith((b' ',b'\t')):
            lines[-1].extend(line[1:])
        elif lines and lines[-1][:6].upper()==b'PHOTO;' and b':' not in line:
            lines[-1].extend(line)
        else:
            lines.append(bytearray(line))
    if lines is not None:
        raise ValueError('Unclosed vCard')


def read(source, path):
    if path.stat().st_size > 128*1024*1024:
        raise ValueError('Split files larger than 128 MiB')
    raw = path.read_bytes()
    if source == 'linkedin' and raw.startswith(b'PK'):
        import zipfile
        try:
            with zipfile.ZipFile(path) as archive:
                entries = [e for e in archive.infolist()
                           if e.filename.split('/')[-1].lower() == 'connections.csv']
                if len(entries) != 1 or entries[0].file_size > 128*1024*1024:
                    raise ValueError('Expected one Connections.csv under 128 MiB')
                raw = archive.read(entries[0])
        except (zipfile.BadZipFile, RuntimeError) as exc:
            raise ValueError('Choose an unencrypted LinkedIn export ZIP') from exc
    if source in ('apple','samsung'):
        yield from cards(raw,recover=True)
    elif source in ('linkedin','google'):
        try:
            yield from spreadsheet(raw.decode('utf-8-sig'),source)
        except csv.Error as exc:
            raise ValueError('Malformed contact CSV') from exc
    else:
        raise ValueError('Unknown contact source')
