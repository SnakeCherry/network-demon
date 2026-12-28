"""Local read-only questions. Never submit spoken queries to the note interpreter."""
import re

from . import graph, lookup, intelligence


PAIR = re.compile(
    r"(?:(?:how )?(?:do|did|might|could) (.+?) and (.+?) (?:know|meet|have met) (?:one another|each other)"
    r"|how are (.+?) and (.+?) (?:connected|linked|related)"
    r"|(?:what is|what's|show me) the (?:connection|link|path) between (.+?) and (.+))", re.I)
LINKED = re.compile(
    r"(?:(?:do I know anyone|who (?:is|is potentially|might be)|who do I know (?:who is )?)\s*"
    r"(?:linked|connected|related) to|who (?:knows|might know)|who does (.+?) know$) *(.+)?", re.I)
PERSON = [
    (r"what (?:does|did) (.+?) (?:like|enjoy)|what (?:is|was) (.+?) interested in", ('likes',)),
    (r"how (?:do I know|did I meet) (.+)", ('met', 'relationship')),
    (r"what does (.+?) speciali[sz]e in", ('specialism', 'role', 'work')),
    (r"where did (.+?) study|where was (.+?) educated", ('education',)),
    (r"where (?:does|did) (.+?) work|where has (.+?) worked", ('employer', 'former', 'affiliation')),
    (r"what (?:did we|did I) (?:discuss|talk about) with (.+)", ('discussion',)),
    (r"what (?:can|could|might) (.+?) help me with", lookup.HELP),
    (r"(?:tell me about|what do I know about|who is(?! interested in | an expert in )|remind me about) (.+)", ()),
]


def answer(db, question, previous=None, *, related=False):
    """Return the response and a single unambiguous subject for a follow-up."""
    text = ' '.join(question.strip().rstrip('?.!').replace('’', "'").split())
    if not text:
        raise ValueError('Ask a question')
    result = intelligence.answer(db,text)
    if result is not None:
        return result, None
    intro = re.fullmatch(r"(?:who (?:could|can|might) introduce me to|how (?:do|can) I get (?:an introduction|introduced) to|best introduction to) (.+)", text, re.I)
    if intro:
        return graph.introduction_report(graph.build(db), intro[1]), None
    pair = PAIR.fullmatch(text)
    if pair:
        first, second = (part for part in pair.groups() if part)
        return graph.explain(graph.build(db), first, second), None
    linked = LINKED.fullmatch(text)
    if linked:
        target = linked[1] or linked[2]
        if not target:
            raise ValueError('Give a name or company')
        if target.lower() in ('he', 'she', 'they', 'him', 'her', 'them'):
            if not previous:
                raise ValueError('Which person do you mean?')
            target = str(previous)
        return graph.explain(graph.build(db), target), None
    for pattern, kinds in PERSON:
        match = re.fullmatch(pattern, text, re.I)
        if not match:
            continue
        name = next(value for value in match.groups() if value)
        if name.lower() in ('he', 'she', 'they', 'him', 'her', 'them'):
            if not previous:
                raise ValueError('Which person do you mean?')
            name = str(previous)
        people = lookup.people(db, name)
        if len(people) > 1:
            raise ValueError('Which person? ' + ', '.join(f"{p['name']} (#{p['id']})" for p in people))
        if not people:
            return 'No matching contact.', None
        person = people[0]
        if kinds == lookup.HELP and person['status']:
            return person['status'] + '. No outreach suggestion.', None
        if kinds:
            person['entries'] = [item for item in person['entries'] if item['kind'] in kinds]
            if not person['entries']:
                return f"No matching detail recorded for {person['name']}.", person['id']
        return lookup.render(people), person['id']
    text = re.sub(r"^(?:who do I know (?:who |that )?|do I know anyone (?:who |that )?)",
                  "Who ", text, flags=re.I)
    text = re.sub(r"^who (?:used to work|has previously worked) (?:at|for) ", "Who worked at ", text, flags=re.I)
    text = re.sub(r"^who (?:could|can) I ask about ", "Who can help with ", text, flags=re.I)
    text = re.sub(r"^who (?:can|could) help me (?:to )?(?:find|understand) ",
                  "Who can help with ", text, flags=re.I)
    if related:
        from .semantic import find
        people = find(db, text)
    else:
        people = lookup.find(db, text)
    return lookup.render(people), people[0]['id'] if len(people) == 1 else None
