"""Local, source-backed observations. These never request tasks."""
import re


PREDICATES = {
    'likes': r"likes?|loves?|enjoys?|prefers?|(?:is|are) (?:into|keen on|interested in)",
    'dislikes': r"dislikes?|hates?|(?:doesn't|does not|don't|do not) like",
    'past_interest': r"used to (?:like|love|enjoy)|no longer (?:likes?|loves?|enjoys?)|stopped (?:liking|enjoying)",
    'specialism': r"speciali[sz]es? in|(?:is|are) (?:an expert|a specialist) in",
    'connection': r"knows?|worked with|works with|went to school with|was introduced to|is friends with",
    'work': r"works? on|(?:is|are) working on|leads?|runs?|builds?",
    'role': r"(?:is|are) an?",
    'offer': r"offered to (?:help me (?:with|on)|advise me on|review|help with)|offered me help with",
    'relationship': r"(?:is|was) my",
}
AMBIGUOUS = re.compile(r"\b(?:but|unless|maybe|might|perhaps|if|except|neither|nor|not|never|instead|"
                       r"who|said|asked|actually|doesn't|don't|no longer|used to)\b", re.I)
SPLIT = re.compile(r",\s*(?:and\s+)?|\s+and\s+", re.I)


def extract(body, name):
    """Require a named subject or a contact pronoun in a simple statement."""
    if not name:
        return []
    person = re.escape(name)
    subject = rf"(?:{person}|she|he|they)"
    patterns = [
        ('met', rf"(?:I )?met {person} (?:at|during|through|in|via|on)"),
        ('met', r"we met (?:at|during|through|in|via|on)"),
        ('discussion', r"we (?:discussed|talked about|spoke about)"),
        ('promise', r"I (?:promised|offered|agreed) to"),
        *[(kind, rf"{subject} (?:also )?(?:{predicate})")
          for kind, predicate in PREDICATES.items()],
    ]
    observations = []
    # Speech recognition may insert commas where the speaker paused.
    sentences = re.split(r"[.;!\n]+|,\s+(?=(?:we|I|she|he|they)\s)", body, flags=re.I)
    for sentence in sentences:
        quote = sentence.strip()
        if not quote or any(c in quote for c in '"“”?:'):
            continue
        for kind, pattern in patterns:
            match = re.fullmatch(pattern + r"\s+(.+)", quote.replace("’", "'"), re.I)
            if not match:
                continue
            value = quote[match.start(1):]
            if AMBIGUOUS.search(value) or re.search(
                    r"\b(?:and|,)\s+(?:she|he|they|we|I|my|his|her|their)\b", value, re.I):
                break
            if kind == 'role' and re.match(r"(?:friend|relative|fan|student) of\b", value, re.I):
                break
            parts = SPLIT.split(value) if kind in ('likes', 'dislikes', 'past_interest') else [value]
            for part in parts:
                if part.strip():
                    observations.append(dict(kind=kind, value=part.strip(), quote=quote))
            break
    return observations


def timeline(history):
    """Keep every source. Only the latest explicit preference for a topic is active."""
    current = {}
    for encounter in sorted(history,key=lambda item:(item.get('created') or '',item['id'])):
        for item in encounter['observations']:
            kind = item['kind']
            topic = item['value'].casefold()
            if kind in ('likes', 'dislikes', 'past_interest'):
                key = ('preference', topic)
            else:
                key = (kind, topic)
            current[key] = dict(item, note=encounter['id'], created=encounter['created'])
    result = {}
    for item in sorted(current.values(), key=lambda entry: -entry['note']):
        result.setdefault(item['kind'], []).append(item)
    return result


def align_interest(body, raw, observations):
    """Map a reformatted list to a literal source value. Never accept added words."""
    interest = raw.get('interest')
    if not isinstance(interest, str) or not interest:
        return raw
    if any(item['kind'] in ('dislikes', 'past_interest') and item['value'] == interest
           for item in observations):
        return dict(raw, interest='')
    if interest not in body:
        values = [item['value'] for item in observations if item['kind'] == 'likes']
        if len(values) > 1 and SPLIT.split(interest) == values:
            return dict(raw, interest=values[0])
    return raw


def changed_hobby(body, observations, known):
    """Narrow exception for a standalone change to an already recorded preference."""
    if len(observations) != 1 or observations[0]['kind'] != 'past_interest':
        return False
    item = observations[0]
    return (body.strip().rstrip('.') == item['quote']
            and item['value'].casefold() in known
            and re.fullmatch(r"[\w -]{1,60}", item['value'])
            and not re.search(r"contact|message|mail|call|reach|communicat|correspond|"
                              r"draft|send|text|reply|follow|ping|notif|letter|chat",
                              item['value'], re.I))
