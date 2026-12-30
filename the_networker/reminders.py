"""Resolve explicit local reminder dates, always relative to the capture day."""
import re
from datetime import timedelta

WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
REQUEST = re.compile(r"\b(?:remind me|(?:set|add|create) (?:a )?reminder)\b", re.I)
TIME = re.compile(
    r"\b(?:(?:the )?day after tomorrow|today|tomorrow|next (?:" + "|".join(WEEKDAYS)
    + r")|in (?:[1-9]\d?|" + "|".join(NUMBERS[1:]) + r") (?:days?|weeks?))\b", re.I)


def reminder_date(phrase, captured):
    phrase = phrase.lower()
    if not TIME.fullmatch(phrase):
        return None
    if phrase.startswith("next "):
        days = (WEEKDAYS.index(phrase[5:]) - captured.weekday()) % 7 or 7
    elif phrase.startswith("in "):
        _, count, unit = phrase.split()
        days = int(count) if count.isdigit() else NUMBERS.index(count)
        if unit.startswith("week"):
            days *= 7
    elif phrase == "today":
        days = 0
    else:
        days = 1 if phrase == "tomorrow" else 2
    return captured + timedelta(days=days)


def requested_time(note):
    """Only one unambiguous date in the request itself can schedule a task."""
    request = REQUEST.search(note)
    if not request:
        return None
    if REQUEST.search(note, request.end()):
        return ""
    clause = re.split(r"[.!?]", note[request.end():], maxsplit=1)[0]
    times = TIME.findall(clause)
    if len(times) != 1 or re.search(r"\b(?:or|maybe|possibly|instead|not|unless|if)\b", clause, re.I):
        return ""
    return times[0]
