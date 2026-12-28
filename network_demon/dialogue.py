"""Resolve references against ordered result IDs. No free text history is persisted."""
import re

ORDINAL = re.compile(r'\b(?:the )?(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last|\d+(?:st|nd|rd|th))(?: person| one| result)?\b',re.I)
WORDS = 'first second third fourth fifth sixth seventh eighth ninth tenth'.split()
FILTER = re.compile(r'^(?:which|who) (?:of |among )?(?:those|these|them)(?: people)? (.+)$',re.I)
PRONOUN = re.compile(r'\b(?:he|she|they|him|her|them)\b',re.I)


def rewrite(question,ids,focus):
    text = re.sub(r'^and ', '', ' '.join(question.split()).rstrip('?.!'), flags=re.I)
    subset = FILTER.fullmatch(text)
    if subset:
        if not ids:
            raise ValueError('Ask for a list of people first.')
        predicate = subset[1]
        predicate = re.sub(r'^(?:attend(?:ed)?|went to|studied at) ', 'studied at ',predicate,flags=re.I)
        predicate = re.sub(r'^work ', 'works ', predicate,flags=re.I)
        predicate = re.sub(r'^speciali[sz]e in ', 'specialises in ',predicate,flags=re.I)
        if not re.match(r'^(?:studied at|works? (?:at|for)|worked (?:at|for)|likes?|enjoys?|speciali[sz]es in|can help(?: me)? with) .+',predicate,re.I):
            raise ValueError('Filter by education, employer, interests or expertise.')
        return 'Who '+predicate,ids,False
    match = ORDINAL.search(text)
    if match and (match.start()==0 or re.match(r'^(tell me about|what (does|can|did)|where (does|did)|who is|how do i know|what about) $',text[:match.start()],re.I)):
        token = match[1].lower()
        pos = len(ids) if token=='last' else WORDS.index(token)+1 if token in WORDS else int(token[:-2])
        if not 1<=pos<=len(ids):
            raise ValueError('Choose a position in the last displayed list.')
        if match.end()==len(text) and (match.start()==0 or text.lower().startswith('what about ')):
            return 'Tell me about '+str(ids[pos-1]),None,True
        if match.end()!=len(text) and not re.fullmatch(r' (?:like|enjoy|study|work|speciali[sz]e in|help me with)',text[match.end():],re.I):
            return text,None,False
        return text[:match.start()]+str(ids[pos-1])+text[match.end():],None,True
    follow = re.fullmatch(r'(?:(?:his|her|their) )?(interests|likes|work|expertise)',text,re.I)
    if follow and focus:
        verb = follow[1].lower()
        text = {'interests':f'What does {focus} like','likes':f'What does {focus} like',
                'work':f'Where does {focus} work','expertise':f'What does {focus} specialise in'}[verb]
        return text,None,True
    return text,None,bool(PRONOUN.search(text))
