"""Application policy layered over the frozen benchmark interpreter."""
import re
from datetime import date

from . import relationships
from .facts import attribute
from .intent import FIELDS, validate
from .outreach import direct_request
from .reminders import reminder_date, requested_time

REQUEST = r"(?:^|[.!?,]\s*|\b(?:and|but|then|please(?: also)?|could you|can you)\s+)"
RESEARCH = re.compile(REQUEST + r"(?:research|investigate|look into|do a deep dive on)\b", re.I)
SAVE = re.compile(REQUEST + r"(?:save|store|record|log|remember|keep (?:this|a|the) note)\b", re.I)
CORRECTION = re.compile(r"^([A-Z][\w-]*(?: [A-Z][\w-]*)?), (?i:sorry|correction|I mean),? "
                        r"([A-Z][\w-]*(?: [A-Z][\w-]*)?)[.!]")
NO_RESEARCH = re.compile(
    r"\b(?:don't|do not|skip|cancel|never) (?:also )?(?:the )?(?:research|investigate|look into|deep dive)", re.I)
WAIT = re.compile(r"(?:^|[,.!?;]\s*|\b(?:actually|but|and)\s+)(?:please\s+)?wait[.!?]*\s*$", re.I)
CANCEL = re.compile(r"\b(?:never|disregard|not now|no need|hold off|forget (?:that|it)|actually no|not yet|scratch that|"
                    r"ignore (?:that|the draft)|won't|avoid|stop|don't|cancel|no longer|"
                    r"no (?:more|further)|unsubscribe|opt[- ](?:[^.!?]{1,50} )?out|"
                    r"pause|withdraw|call (?:it|that) off|"
                    r"(?:take|remove) [^.!?]{1,60} (?:off|from) (?:the |our |my )?[^.!?]*list)\b", re.I)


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


def interpret(note, raw, selected=None, captured=None, *, known_likes=()):
    text = note.replace("’", "'")
    wait = WAIT.search(text)
    when = requested_time(note)
    if isinstance(raw, dict):
        if when and raw.get("reminder") == "":
            raw = dict(raw, reminder=when)
        if when and not selected and raw.get("name") == "" and text.lower().startswith("remind me "):
            target = re.search(r"(?i:\bto (?:call|ask|thank|meet|visit|contact|email) )"
                               r"([A-Z][\w-]*(?: [A-Z][\w-]*)?)\b", note)
            if target:
                raw = dict(raw, name=target[1])
        subject = selected or raw.get("name")
        observations = relationships.extract(note, subject) if isinstance(subject, str) else []
        raw = relationships.align_interest(note, raw, observations)
        cancel = CANCEL.search(text)
        if cancel and cancel[0].casefold() == "no longer" and known_likes:
            if relationships.changed_hobby(note, observations, known_likes):
                cancel = CANCEL.search(text, cancel.end())
        if raw.get("stop") is False and (wait or cancel):
            raw = dict(raw, stop=True)
        # A selected name echoed by the model is context, never transcript evidence.
        if selected and raw.get("name") == selected and selected not in note:
            raw = dict(raw, name="")
    data = validate(note, raw, selected)
    reasons = []
    if wait:
        reasons.append("Should outreach stay paused or is this a permanent opt-out?")
    corrected = CORRECTION.match(note)
    if corrected and data["name"] == corrected[1]:
        data = validate(note, dict(raw, name=corrected[2]), selected)
    if re.search(r"\b[A-Z]\w+ and [A-Z]\w+\b.*\b(?:he|she|him|her|they|them|his|their)\b", text, re.S):
        reasons.append("Which person does the pronoun refer to?")
    if data["name"] and data["name"].lower() in {"he","she","him","her","they","them","it"}:
        reasons.append("Who is the contact?")
    attribute(note, data, reasons)
    actions = [a for a in data["actions"] if a in ("save", "search")]
    facts = any(data.get(k) for k in ("employer", "former", "interest", "transition", "introduction"))
    research = RESEARCH.search(text) and not NO_RESEARCH.search(text)
    if "search" not in actions and (SAVE.search(text) or facts):
        actions = ["save"]
    elif (research or data["stop"]) and not facts:
        actions = [a for a in actions if a != "save"]
    if research:
        actions = [a for a in actions if a != "search"] + ["research"]
    if when is not None and (not data["stop"] or re.search(
            r"(?:[.!?]\s*|\bbut\s+)remind me\b[^.!?]*[.!?]?$", text, re.I)):
        actions.append("remind")
        if when and data["reminder"] in when:
            data["reminder"] = when
            data["due"] = reminder_date(when, captured or date.today()).isoformat()
        else:
            reasons.append("Which reminder date should I use?")
    else:
        data["reminder"] = ""
    if not (data["stop"] or data["clarify"] or reasons) and direct_request(note, data["name"], selected):
        if not facts and not SAVE.search(text):
            actions = [action for action in actions if action != "save"]
        actions.append("draft")
    if data["clarify"] or (not actions and not data["stop"]):
        reasons.append("Confirm the person and instructions in a corrected note.")
    data.update(evidence=evidence(note, data), actions=actions, clarify=bool(reasons), questions=reasons)
    return data
