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
    """Recognise an optional same-person preface, then one direct request."""
    text = note.strip().replace("’", "'").removesuffix(".").removesuffix("?").strip()
    if selected and name and selected.casefold() != name.casefold():
        return False
    target = (selected or name or "").casefold()
    if not target or target in _GENERIC or _UNCERTAIN.search(target) or len(target.split()) > 4:
        return False
    if not all(part.replace("-", "").replace("'", "").isalpha() for part in target.split()):
        return False

    prefix = re.match(
        r"^(?:please )?(?:save|research|investigate|look into) " + re.escape(target)
        + r"(?: and (?:their|his|her) work at [\w-]+(?: [\w-]+){0,3}?)? and (?:then )?",
        text, re.I)
    if prefix:
        # Do not let an arbitrary clause masquerade as an employer or subject.
        preface = prefix[0].casefold().replace(" and ", " ").removesuffix("then ")
        if _UNCERTAIN.search(preface):
            return False
        text = text[prefix.end():]
    if _UNCERTAIN.search(text) or any(c in text for c in ".!?"):
        return False
    match = _REQUEST.fullmatch(text)
    if not match:
        return False
    if match["recipient"]:
        return match["recipient"].casefold() == target
    return bool(selected or prefix)
