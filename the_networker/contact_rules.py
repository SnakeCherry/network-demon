"""Explicit local name tags and region-specific phone evidence."""
import json
import os
import re
from pathlib import Path

DEFAULT = Path(os.environ.get('ND_RULES',Path(__file__).resolve().parents[1] / 'contact-rules.local.json'))


def load(path=DEFAULT):
    if not path.exists() and path == DEFAULT:
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data,dict) or data.get('region') not in (None,'GB'):
        raise ValueError('Expected a rules object with optional GB region')
    tags = data.get('education',{})
    if not isinstance(tags,dict) or any(not tag.strip() or not isinstance(values,list) or
            not values or not all(isinstance(v,str) and 0<len(v.strip())<=240 for v in values)
            for tag,values in tags.items()):
        raise ValueError('Education tags require lists of institution names')
    institutions = data.get('institutions', {})
    if not isinstance(institutions,dict) or any(
            not name.strip() or not isinstance(spec,dict) or
            any(not isinstance(spec.get(field,[]),list) or
                any(not isinstance(s,str) or not s.strip() for s in spec[field])
                for field in ('aliases','domains') if field in spec)
            for name,spec in institutions.items()):
        raise ValueError('Expected institution names with domain and alias lists')
    return data


def phone(value, region):
    # Only infer domestic prefixes with an explicit local region.
    value = re.sub(r'^\+44\(0\)', '+44', value.replace(' ', ''))
    if region == 'GB' and re.fullmatch(r'0[12378]\d{9}',value):
        return '+44'+value[1:]
    return value


def prepare(item,rules):
    name = item['name']
    education = set()
    for tag, institutions in sorted(rules.get('education',{}).items(),key=lambda row:-len(row[0])):
        expr = re.escape(tag).replace("'", "['’]").replace(r'\ \-\ ',r'\s*[-–—]\s*')
        pattern = rf'(?:\(\s*{expr}\s*\)|\s*[-–—]\s*{expr}(?!\w))'
        updated = re.sub(pattern,' ',name,flags=re.I)
        if updated != name and updated.strip():
            education.update(institutions)
            name = ' '.join(updated.split())
    # Some address books use ORG for school or college labels.
    aliases = {k.casefold(): v for k,v in rules.get('education',{}).items()}
    retained = []
    for kind,value in item['facts']:
        if kind=='affiliation' and value.casefold() in aliases:
            education.update(aliases[value.casefold()])
            item.setdefault('education_labels',[]).append(value)
        else:
            retained.append((kind,value))
    item['facts'] = retained
    if education:
        item['original_name'] = item['name']
        item['name'] = name
        item['education'] = sorted(education)
    converted = []
    for kind,value in item['facts']:
        if kind=='phone':
            canonical = phone(value,rules.get('region'))
            if canonical!=value:
                item.setdefault('original_phones',[]).append(value)
            value = canonical
        converted.append((kind,value))
    item['facts'] = sorted(set(converted))


def proposed(notes):
    labels = {'company':'affiliation','employer':'affiliation','role':'role','likes':'likes',
              'interests':'likes','specialism':'specialism','expertise':'specialism',
              'school':'education','education':'education','met':'met'}
    for text in notes:
        for line in text.splitlines():
            label,sep,value = line.partition(':')
            kind = labels.get(label.strip().casefold())
            if sep and kind and 0<len(value.strip())<=240:
                yield kind,value.strip(),line
            elif 0<len(line.strip())<=240:
                yield 'contact_note',line.strip(),line
