"""Optional local, evidence-only expertise retrieval. No generation or persistent index."""
from functools import lru_cache
import os
import re

from . import lookup, store

FIELDS = ('offer', 'specialism', 'work', 'role')
MIN_SCORE = .50
MARGIN = .08


class ModelUnavailable(ValueError):
    """Optional encoder is missing or cannot start."""


@lru_cache(maxsize=1)
def encoder():
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2',
                                   local_files_only=True, device='cpu', trust_remote_code=False)
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        raise ModelUnavailable('Install the optional search environment and cache MiniLM locally') from error


def similarity(topic, values):
    vectors = encoder().encode([topic, *values], normalize_embeddings=True, show_progress_bar=False)
    return (vectors[1:] @ vectors[0]).tolist()


def find(db, question, score=similarity, *, scope=None, profiles=None):
    kinds, _ = lookup.parse(question)
    if kinds not in (lookup.HELP, ('specialism',)):
        return lookup.find(db, question,scope=scope)
    topic = re.sub(r'^who\s+', '', question.strip().rstrip('?'), flags=re.I)
    for pattern, fields in lookup.QUESTIONS:
        if fields == kinds:
            topic = re.sub('^(?:'+pattern+r')\s+', '', topic, flags=re.I)
            break
    if re.search(r'\b(?:and|or|not|except|without)\b', topic, re.I):
        return lookup.find(db, question,scope=scope)
    fields = FIELDS if kinds == lookup.HELP else kinds
    options = []
    allowed = set(scope) if scope is not None else None
    if profiles is None:
        profiles = store.network_profiles(db)
    for profile in profiles.values():
        if allowed is not None and profile["id"] not in allowed:
            continue
        if profile['held'] or profile['blocked']:
            continue
        person = lookup._describe(profile)
        for item in person['entries']:
            if item['kind'] not in fields:
                continue
            value = item['value']
            # Short identifiers embedded in longer tokens can name distinct technologies.
            if len(topic) <= 4 and re.search(r'\b'+re.escape(topic)+r'[\w+#]', value, re.I):
                continue
            options.append((person, item))
    exact = re.compile(r'(?<![\w+#])'+re.escape(topic)+r'(?![\w+#])', re.I)
    values = sorted({entry['value'] for _, entry in options})
    if not values:
        return []
    scores = {v: 1.0 for v in values if exact.search(v)}
    match = 'literal'
    if not scores and re.fullmatch(r'[A-Z]{2,5}', topic):
        expansions = {v.casefold() for v in values
                      if ''.join(word[0] for word in re.findall(r'[\w]+', v)).upper() == topic}
        if len(expansions) > 1:
            return []
        if expansions:
            scores = {v: 1.0 for v in values if v.casefold() in expansions}
            match = 'initials'
    if not scores:
        if score is None:
            return []
        match = 'related'
        scores = dict(zip(values, score(topic, values), strict=True))
        best = max(scores.values())
        if best < MIN_SCORE:
            return []
        scores = {v: s for v, s in scores.items() if s >= MIN_SCORE and s >= best-MARGIN}
    matches = {}
    for person, entry in options:
        value = entry['value']
        if value not in scores:
            continue
        result = matches.setdefault(person['id'], dict(person, entries=[]))
        result['entries'].append(dict(entry, match=match,
                                      similarity=round(scores[value], 4) if match=='related' else None))
    def priority(entry):
        return (-(entry['similarity'] or 1), fields.index(entry['kind']), -entry['note'])
    for result in matches.values():
        result['entries'].sort(key=priority)
    return sorted(matches.values(), key=lambda p: priority(p['entries'][0]))
