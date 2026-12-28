"""Local, source-backed observations. These never request tasks."""
import re


PREDICATES = {
    'likes': r"likes?|loves?|enjoys?|prefers?|(?:is|are) (?:into|keen on|interested in)",
    'dislikes': r"dislikes?|hates?|(?:doesn't|does not|don't|do not) like",
    'past_interest': r"used to (?:like|love|enjoy)|no longer (?:likes?|loves?|enjoys?)|stopped (?:liking|enjoying)",
    'specialism': r"speciali[sz]es? in|(?:is|are) (?:an expert|a specialist) in",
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
    for sentence in re.split(r"[.;!\n]+", body):
        quote = sentence.strip()
        if not quote or any(c in quote for c in '"“”?:'):
            continue
        for kind, pattern in patterns:
            match = re.fullmatch(pattern + r"\s+(.+)", quote.replace("’", "'"), re.I)
            if not match:
                continue
            value = quote[match.start(1):]
            if AMBIGUOUS.search(value):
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
    for encounter in history:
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
