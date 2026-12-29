"""Dated evidence across a single two-person export. No generated quotations."""
from collections import defaultdict
from datetime import date
import re

from .whatsapp import FACTS, TOPICS

ACTIVITIES = {
    'tennis': 'tennis', 'rugby': 'rugby', 'football': 'football',
    'cinema': r'cinema|movies?', 'concert': r'concerts?|gigs?', 'theatre': 'theatre',
    'dinner': 'dinner', 'lunch': 'lunch', 'coffee': r'coffee|caf[eé]',
    'formal dinner': r'formal(?: dinner)?', 'party': r'party', 'walk': r'walk|hike',
    'hackathon': r'hackathons?', 'workshop': r'workshops?', 'trip': r'trip',
    'presentation': r'presentations?', 'project': r'projects?', 'study session': r'study session|library',
    'photo shoot': r'photo ?shoot', 'ice skating': r'ice skating|ice rink',
    'climbing': r'climbing|bouldering', 'training': r'training session',
}
UNSAFE = re.compile(r'["“”<>]|https?://|\b(?:forwarded|said|told|wrote|quoted|says|imagine|wish|if|might|maybe|would|could have)\b',re.I)
CANCEL = re.compile(r"\b(?:cancel\w*|never|not|instead|no|can[’']t|didn[’']t|postpone\w*|couldn[’']t)\b",re.I)
PLAN = re.compile(r"\b(?:shall we|let[’']s|are we|want to|fancy|meet (?:me|you|at)|see you|join me|we should|tomorrow|tonight|on (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",re.I)
DONE = re.compile(r"^(?:we (?:went|played|had|did|finished|attended|worked on)|thanks for (?:coming|joining|playing|going|having|meeting|taking)|(?:it was )?(?:great|nice|lovely|fun) (?:seeing|meeting|playing|working) (?:with )?you|i (?:really )?enjoyed .+ with you)\b",re.I)
CHANGE = re.compile(r"^(?:you and i |we )(became friends|lost touch|reconnected|became flatmates|started working together|got back in touch|became teammates)[.!]*$",re.I)
INTEREST = re.compile(r"^i (?:really )?(love|like|enjoy|am into|used to love|used to enjoy|used to like|no longer enjoy|no longer like|stopped playing) (rowing|chess|badminton|squash|dancing|baking|cycling|painting|skiing|reading|gardening|hiking|running|swimming|tennis|football|rugby|climbing|music|photography|coding|cooking|theatre)(?: again)?[.!]*$",re.I)


def labels(body, vocabulary):
    return {key for key,pattern in vocabulary.items()
            if re.search(r'\b(?:'+pattern+r')\b',body,re.I)
            and not (key.lower()=='theatre' and 'lecture theatre' in body.lower())}


def extract(messages, outgoing=()):
    """Use outgoing turns only for activity context, never for personal attributes."""
    facts, interests, recent, mentions = {}, {}, {}, defaultdict(dict)
    turns=[(d,n,t,True) for d,n,t in messages]+[(d,n,t,False) for d,n,t in outgoing]
    for day,line,text,incoming in sorted(turns):
        body=text.strip().replace('’',"'")
        ordinal=date.fromisoformat(day).toordinal()
        if UNSAFE.search(body) or body.startswith("'"):
            continue
        if incoming:
            match=INTEREST.fullmatch(body)
            if match:
                kind='past_interest' if match[1].lower().startswith(('used','no','stopped')) else 'likes'
                interests[match[2].lower()]=(kind,day,line)
                continue
            past=re.fullmatch(FACTS['past_interest']+r'[.!]?',body,re.I)
            if past:
                interests[past[1].lower()]=('past_interest',day,line)
                continue
            change=CHANGE.fullmatch(body)
            if change:
                facts['relationship_event',change[1].lower()]=(day,line,'pending')
                continue
        if incoming:
            for topic in labels(body,TOPICS):
                mentions[topic][day]=line
        if CANCEL.search(body):
            recent.clear()
            continue
        activities=labels(body,ACTIVITIES)
        recent={a:t for a,t in recent.items() if ordinal-t<=7}
        if incoming and DONE.search(body) and '?' not in body and not PLAN.search(body):
            choices=activities or (set(recent) if re.search(r'\b(together|yesterday|last night|with me)\b',body,re.I) else set())
            if len(choices)==1:
                activity=next(iter(choices))
                facts['experience',activity]=(day,line,'pending')
                recent.pop(activity,None)
        elif PLAN.search(body):
            for activity in activities:
                recent[activity]=ordinal
    for value,(kind,day,line) in interests.items():
        facts[kind,value]=(day,line,'accepted')
    for topic,days in sorted(mentions.items()):
        if len(days)>=2:
            facts['recurring',topic]=(max(days),days[max(days)],'pending')
    return facts


def summary(messages,outgoing):
    """Count observed days, not friendship strength. No body or sender labels leave here."""
    days=sorted({d for d,_,_ in messages})
    if not days:
        return None
    both=set(days)&{d for d,_,_ in outgoing}
    gaps=[(date.fromisoformat(b)-date.fromisoformat(a)).days for a,b in zip(days,days[1:])]
    activity=dict(first=days[0],last=days[-1],days=len(days),mutual=len(both))
    if gaps and max(gaps)>=30:
        activity.update(gap=max(gaps),resumed=days[gaps.index(max(gaps))+1])
    return activity
