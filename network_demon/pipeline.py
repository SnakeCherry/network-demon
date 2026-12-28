"""Application policy layered over the frozen benchmark interpreter."""
import re
from datetime import date, timedelta

from .intent import FIELDS, validate
from .outreach import direct_request

RESEARCH = re.compile(r"\b(?:research|investigate|look into|do a deep dive on)\b", re.I)
NO_RESEARCH = re.compile(
    r"\b(?:don't|do not|skip|cancel|never) (?:the )?(?:research|investigate|look into|deep dive)", re.I)
CANCEL = re.compile(r"\b(?:never|disregard|not now|no need|hold off|forget (?:that|it)|actually no|not yet|scratch that|"
                    r"ignore (?:that|the draft)|won't|avoid|stop|don't|cancel|no longer|"
                    r"no (?:more|further)|unsubscribe|opt[- ](?:[^.!?]{1,50} )?out|"
                    r"pause|withdraw|call (?:it|that) off|"
                    r"(?:take|remove) [^.!?]{1,60} (?:off|from) (?:the |our |my )?[^.!?]*list)\b", re.I)
WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
TIME = re.compile(r"\b(?:tomorrow|next (?:" + "|".join(WEEKDAYS) + r"))\b", re.I)
MOVE = re.compile(r"\b(?:moving|will move) from ([\w& -]+?) to ([\w& -]+?) in "
                  r"(January|February|March|April|May|June|July|August|September|October|November|December)\b", re.I)


def reminder_date(phrase, captured):
    phrase = phrase.lower()
    if phrase == "tomorrow":
        return captured + timedelta(days=1)
    if phrase.startswith("next ") and phrase[5:] in WEEKDAYS:
        return captured + timedelta(days=(WEEKDAYS.index(phrase[5:])-captured.weekday()) % 7 or 7)
    return None


def evidence(note, data):
    """Retain source offsets for review. A mention alone cannot prove attribution."""
    spans = {}
    for key in FIELDS:
        value = data[key]
        if value:
            match = re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", note)
            if not match:
                raise ValueError(f"Partial word in {key}")
            spans[key] = match.span()
    return spans


def interpret(note, raw, selected=None, captured=None):
    text = note.replace("’", "'")
    if isinstance(raw, dict):
        if raw.get("stop") is False and CANCEL.search(text):
            raw = dict(raw, stop=True)
        # A selected name echoed by the model is context, never transcript evidence.
        if selected and raw.get("name") == selected and selected not in note:
            raw = dict(raw, name="")
    data = validate(note, raw, selected)
    reasons = []
    corrected = re.match(r"^([A-Z][\w-]*(?: [A-Z][\w-]*)?), (?i:sorry),? ([A-Z][\w-]*(?: [A-Z][\w-]*)?)[.!]", note)
    if corrected and data["name"] == corrected[1]:
        data = validate(note, dict(raw, name=corrected[2]), selected)
    actions = data["actions"]
    if re.search(r"\b[A-Z]\w+ and [A-Z]\w+\b.*\b(?:he|she|him|her|they|them|his|their)\b", text, re.S):
        reasons.append("Which person does the pronoun refer to?")
    if data["name"] and data["name"].lower() in {"he","she","him","her","they","them","it"}:
        reasons.append("Who is the contact?")
    if data["employer"] and re.search(r"\b(?:hosted by|follows|interested in) " +
                                      re.escape(data["employer"]) + r"\b", note, re.I):
        data["employer"] = ""
    for field in ("former", "employer"):
        if data[field] and re.search(r"\b(?:sister|brother|partner|wife|husband)\b[^.!?]*?\b" +
                                     re.escape(data[field]) + r"\b", note, re.I):
            reasons.append("Whose job is this?")
    if data["interest"] and not re.search(
            r"\b(?:enjoys?|likes?|loves?|interest in|interested in|passionate about|into)\s+(?:\w+\s+){0,3}"
            + re.escape(data["interest"]) + r"\b", note, re.I):
        reasons.append("Is this a personal interest?")
    move = MOVE.search(note)
    if move and re.search(r"\b(?:sister|brother|partner|wife|husband)\b[^.!?]*$", note[:move.start()], re.I):
        reasons.append("Who is moving jobs?")
    elif move:
        data["transition"] = dict(previous=move[1], destination=move[2], when=move[3], evidence=move[0])
        data["former"] = data["employer"] = ""
    intro = re.search(r"(?i:offered to introduce me to) ([A-Z][\w-]*(?: [A-Z][\w-]*)?)", note)
    if intro:
        data["introduction"] = dict(name=intro[1], evidence=intro[0])
    if RESEARCH.search(text) and not NO_RESEARCH.search(text):
        actions = [a for a in actions if a != "search"]
        if "research" not in actions:
            actions.append("research")
        facts = ("employer", "former", "interest", "transition", "introduction")
        if not any(data.get(k) for k in facts) and not re.search(r"\bsave\b", text, re.I):
            actions = [a for a in actions if a != "save"]
    elif "research" in actions:
        actions.remove("research")
    actions = [a for a in actions if a != "draft"]
    reminder = re.search(r"\bremind me\b", text, re.I)
    if reminder and (not data["stop"] or re.search(
            r"(?:[.!?]\s*|\bbut\s+)remind me\b[^.!?]*[.!?]?$", text, re.I)):
        if "remind" not in actions:
            actions.append("remind")
        times = TIME.findall(note[reminder.end():])
        if len(times) == 1 and not data["reminder"]:
            data["reminder"] = times[0]
        if len(times) != 1 or data["reminder"] not in times:
            reasons.append("Which reminder date should I use?")
    else:
        actions = [a for a in actions if a != "remind"]
    if "remind" in actions:
        due = reminder_date(data["reminder"], captured or date.today())
        if due:
            data["due"] = due.isoformat()
        else:
            reasons.append("Which day should I remind you?")
    if not (data["stop"] or data["clarify"] or reasons) and direct_request(note, data["name"], selected):
        actions.append("draft")
    if data["clarify"] or (not actions and not data["stop"]):
        reasons.append("Confirm the person and instructions in a corrected note.")
    data.update(evidence=evidence(note, data), actions=actions, clarify=bool(reasons), questions=reasons)
    return data
