"""Only direct, single-recipient requests can create a local draft."""
import re

_REQUEST = re.compile(
    r"(?:(?:could|can|would) you )?(?:please )?"
    r"(?:draft(?: again)?|(?:write|prepare|compose)(?= (?:me )?(?:an? |the )?"
    r"(?:message|email|intro|follow[- ]up|reply)\b))"
    r"(?: (?:me )?(?:an? |the )?(?:message|email|intro|follow[- ]up|reply))?"
    r"(?: (?:to|for) (?P<recipient>.+?))?"
    r"(?: (?:about|regarding|on) (?P<topic>.+))?", re.I)
_UNCERTAIN = re.compile(
    r"""["“”‘«»`\n:;]|(?<!\w)'|'(?!\w)|\b(?:if|unless|maybe|perhaps|later|instead|"""
    r"wait|example|hypothetical|pretend|quote|quoted|sample|said|send|forward|but|or|and|then)\b",
    re.I)
_GENERIC = {"all", "everyone", "everybody", "someone", "anyone", "them", "him", "her", "me"}


def direct_request(note, name, selected=None):
    """Fail closed on surrounding narration, multiple instructions or a mismatched target."""
    text = note.strip().replace("’", "'").removesuffix(".").removesuffix("?").strip()
    if selected and name and selected.casefold() != name.casefold():
        return False
    if not (selected or name) or _UNCERTAIN.search(text) or any(c in text for c in ".!?"):
        return False
    match = _REQUEST.fullmatch(text)
    if not match:
        return False
    recipient = match["recipient"]
    if not recipient:
        return bool(selected)
    target = (selected or name).casefold()
    return (recipient.casefold() == target and target not in _GENERIC
            and all(part.replace("-", "").replace("'", "").isalpha() for part in target.split()))
