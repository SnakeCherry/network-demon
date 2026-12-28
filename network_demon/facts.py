"""Conservative attribution rules for single-contact transcripts."""
import re

MONTH = r"(?P<when>January|February|March|April|May|June|July|August|September|October|November|December)"
SOURCE = r"(?P<previous>[\w& -]+?)"
DESTINATION = r"(?P<destination>[\w& -]+?)"
MOVES = [
    re.compile(r"\bmove from " + SOURCE + " to " + DESTINATION
               + r" is (?:scheduled|planned) for " + MONTH + r"\b", re.I),
    re.compile(r"\b(?:moving|will move|switching) from " + SOURCE + " to " + DESTINATION
               + " in " + MONTH + r"\b", re.I),
    re.compile(r"\b(?:leaving|will leave) " + SOURCE + " for " + DESTINATION
               + " in " + MONTH + r"\b", re.I),
    re.compile(r"\b(?:starts?|starting|joining) (?:at )?" + DESTINATION + " in " + MONTH
               + r",? leaving " + SOURCE + r"(?: behind)?(?=[.!?]|$)", re.I),
]
INTRO = re.compile(
    r"(?i:\b(?:offered to introduce me to|(?:can|will|offered to) "
    r"(?:connect me (?:with|to)|put me in touch with))) ([A-Z][\w'-]*(?: [A-Z][\w'-]*)?)")
OTHER = re.compile(r"\b(?:sister|brother|partner|wife|husband|dad|mom|mum|mother|father|"
                   r"daughter|son|child|cousin|colleague|friend|manager|sibling|roommate|spouse)\b", re.I)
UNCERTAIN = re.compile(r"\b(?:might|could|maybe|not|never|if|denied|declined|\w+n't)\b", re.I)
INTEREST = re.compile(r"\b(?:enjoys?|likes?|loves?|prefers?|interest in|interested in|passionate about|"
                      r"keen on|into|hobby is)\s+(?:\w+\s+){0,3}$", re.I)
TOPIC = re.compile(r"\b(?:about|discussed|debated|regarding|on the topic of)\s+(?:[\w'’-]+\s+){0,3}$", re.I)


def context(note, position):
    return re.split(r"[.!?;]", note[:position].replace("’", "'"))[-1]


def attribute(note, data, reasons):
    for field in ("former", "employer", "interest"):
        value = data[field]
        if not value:
            continue
        before = context(note, note.index(value))
        if OTHER.search(before) or re.search(r"\bI (?:work|worked|enjoy|like|love|prefer)\b", before, re.I):
            data[field] = ""
        elif field == "employer" and re.search(r"\b(?:hosted by|follows|interested in|(?:his|her|their) work at) $", before, re.I):
            data[field] = ""
        elif field == "interest" and (not INTEREST.search(before) or UNCERTAIN.search(before)):
            data[field] = ""
            if not TOPIC.search(before):
                reasons.append("Is this a personal interest?")

    moves = [m for pattern in MOVES for m in pattern.finditer(note)]
    if len(moves) > 1:
        reasons.append("Which employment change belongs to the contact?")
    elif moves:
        move = moves[0]
        before = context(note, move.start())
        if OTHER.search(before) or UNCERTAIN.search(before) or re.search(r"\bI(?:'m| am)? $", before):
            reasons.append("Who is moving jobs and is the move confirmed?")
        else:
            data["transition"] = dict(move.groupdict(), evidence=move[0])
            for field in ("former", "employer"):
                if data[field] in (move["previous"], move["destination"]):
                    data[field] = ""

    offers = list(INTRO.finditer(note))
    if len(offers) > 1:
        reasons.append("Which introduction should I record?")
    elif offers:
        offer = offers[0]
        before = context(note, offer.start())
        if not (OTHER.search(before) or UNCERTAIN.search(before) or re.search(r"\bI $", before)):
            data["introduction"] = dict(name=offer[1], evidence=offer[0])
