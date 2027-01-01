"""Dated evidence across a single two-person export. No generated quotations."""
from collections import defaultdict
from datetime import date
import re

from .whatsapp import FACTS, TOPICS

ACTIVITIES = {
    'tennis': 'tennis', 'rugby': 'rugby', 'football': 'football',
    'cinema': r'cinema|movies?', 'concert': r'concerts?|gigs?', 'theatre': 'theatre',
    'dinner': 'dinner', 'lunch': 'lunch', 'coffee': 'coffee', 'café': r'caf[eé]',
    'formal': r'formal', 'party': r'party', 'walk': r'walk|hike',
    'hackathon': r'hackathons?', 'workshop': r'workshops?', 'trip': r'trip',
    'presentation': r'presentations?', 'project': r'projects?', 'study session': 'study session', 'library': 'library',
    'photo shoot': r'photo ?shoot', 'ice skating': r'ice skating|ice rink',
    'climbing': r'climbing|bouldering', 'training': r'training session',
}
UNSAFE = re.compile(r'["“”<>]|https?://|\b(?:dreams?|dreamt|dreamed|pretend|forwarded|said|told|wrote|quoted|says|imagine|wish|if|might|maybe|would|could have)\b',re.I)
CANCEL = re.compile(r"\b(?:cancel\w*|never|not|instead|no|sold out|can[’']t|didn[’']t|postpone\w*|couldn[’']t)\b",re.I)
PLAN = re.compile(r"\b(?:shall we|let[’']s|are we|want to|fancy|meet (?:me|you|at)|see you|join me|we should|tomorrow|tonight|on (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",re.I)
DONE = re.compile(r"^(?:we (?:went|played|had|did|finished|attended|worked on)|thanks for (?:coming|joining|playing|going|having|meeting|taking)|(?:it was )?(?:great|nice|lovely|fun) (?:seeing|meeting|playing|working) (?:with )?you|that .+ we (?:went to|did|played) together|i (?:really )?(?:enjoyed|loved) .+ with you)\b",re.I)
CHANGE = re.compile(r"^(?:i am (?:so )?glad )?(?:you and i |we )(became friends|lost touch|reconnected|became flatmates|started working together|got back in touch|became teammates)[.!]*$",re.I)
INTEREST = re.compile(r"^i (?:(?:really|absolutely) )?(love|like|enjoy|am (?:really )?into|used to love|used to enjoy|used to like|no longer enjoy|no longer like|stopped playing) (rowing|chess|badminton|squash|dancing|baking|cycling|painting|skiing|reading|gardening|hiking|running|swimming|tennis|football|rugby|climbing|music|photography|coding|cooking|theatre)(?: again)?[.!]*$",re.I)


def labels(body, vocabulary):
    return {key for key,pattern in vocabulary.items()
            if re.search(r'\b(?:'+pattern+r')\b',body,re.I)
            and not (key.lower()=='theatre' and 'lecture theatre' in body.lower())}


def extract(messages, outgoing=(), *, timeline=None):
    """Use outgoing turns only for activity context, never for personal attributes."""
    return from_turns(ordered_turns(messages,outgoing),timeline=timeline)


def ordered_turns(messages,outgoing):
    turns=[(d,n,t,True) for d,n,t in messages]+[(d,n,t,False) for d,n,t in outgoing]
    ordered=[]
    for turn in sorted(turns):
        if re.search(r'\bwrong (chat|person|number|group)\b',turn[2],re.I):
            if ordered and ordered[-1][0]==turn[0] and ordered[-1][3]==turn[3]:
                ordered.pop()
            continue
        ordered.append(turn)
    return ordered


def from_turns(ordered,*,timeline=None):
    facts, interests, recent, mentions = {}, {}, {}, defaultdict(dict)
    bilateral=defaultdict(dict)
    proposal=None
    agreement=None
    for position,(day,line,text,incoming) in enumerate(ordered):
        body=text.strip().replace('’',"'")
        ordinal=date.fromisoformat(day).toordinal()
        if agreement:
            when,label=agreement
            if ordinal-when<=1 and labels(body,ACTIVITIES)<={label} and re.search(r"\b(?:cancel\w*|postpone\w*|can't make it)\b",body,re.I) and not UNSAFE.search(body):
                facts.pop(('shared_plan',label),None)
            agreement=None
        if UNSAFE.search(body) or body.startswith("'"):
            proposal=None
            continue
        if proposal:
            when,speaker,label=proposal
            proposal=None
            if ordinal-when<=1:
                if speaker==incoming and re.fullmatch(r"(?:at |around |how about )?\d{1,2}(?::\d{2})? *(?:am|pm)?[?.!]*",body,re.I):
                    proposal=(when,speaker,label)
                    continue
                if speaker!=incoming and re.fullmatch(r"(?:yes|yeah|yep|sure|sounds good(?: to me)?|absolutely|i'm in|see you there|let's do it|works for me|that works)[.! ]*",body,re.I):
                    facts['shared_plan',label]=(day,line,'pending')
                    agreement=(ordinal,label)
        for label in labels(body,ACTIVITIES):
            bilateral[day,label][incoming]=line
        if incoming:
            body=re.sub(r"^i'm ", "I am ",body,flags=re.I)
            body=re.sub(r"^i (?:don't|do not) (like|enjoy) (.+?) any ?more[.!]*$",r"I no longer \1 \2",body,flags=re.I)
            body=re.sub(r"^i stopped (?:liking|enjoying|loving) (.+?)(?: (?:recently|last (?:year|month)|(?:\d+ )?(?:weeks?|months?|years?) ago))?[.!]*$",r"I no longer like \1",body,flags=re.I)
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
            proposal=None
            recent.clear()
            continue
        activities=labels(body,ACTIVITIES)
        recent={a:t for a,t in recent.items() if ordinal-t<=7}
        absent=any(not other and re.search(r"\b(?:couldn['’]t|could not|didn['’]t|did not|sorry i missed|wish i had)\b",reply,re.I)
                   for when,_,reply,other in ordered[position+1:position+4]
                   if date.fromisoformat(when).toordinal()-ordinal<=1)
        if incoming and not absent and DONE.search(body) and '?' not in body and not PLAN.search(body):
            choices=activities or (set(recent) if re.search(r'\b(together|yesterday|last night|with me)\b',body,re.I) else set())
            if len(choices)==1:
                activity=next(iter(choices))
                facts['experience',activity]=(day,line,'pending')
                recent.pop(activity,None)
        elif PLAN.search(body):
            if len(activities)==1:
                proposal=(ordinal,incoming,next(iter(activities)))
            for activity in activities:
                recent[activity]=ordinal
    for (day,label),speakers in sorted(bilateral.items()):
        if len(speakers)==2:
            facts['shared_topic',label]=(day,max(speakers.values()),'accepted')
    if timeline is not None:
        timeline.update({topic:dict(first=min(days),last=max(days),days=len(days))
                         for topic,days in mentions.items() if len(days)>=2})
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
