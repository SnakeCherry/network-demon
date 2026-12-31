"""Local read-only questions. Never submit spoken queries to the note interpreter."""
import re

from . import graph, lookup, intelligence, dialogue


CAPABILITIES = """Questions about approved records on this Mac

No model needed for typed questions
  Profiles and follow-ups      What does Jo like? Where do they work?
  Direct and possible links    How are Jo and Ben connected?
  Introduction evidence        Who can introduce me to Ben?
  Education intersection       Who attended both River and North?
  Recorded chronology          Who went from River to North?
  Employment periods           Who worked at Oak in 2020?
  Documented activity          Who is my strongest connection at Oak?
  Narrow a list                Which of those went to North?
  Pick a result                What does the second person like?
  Literal expertise or unique initials    Who can help with ML?

Automatic local MiniLM for unmatched expertise when installed. --literal disables it.
  Related expertise wording    Who can help with photovoltaics?
  Checks for literal and initials matches before embedding eligible topics.

Audio questions use Whisper for transcription. Use --explain to see actual use.
Shared institutions alone cannot confirm acquaintance. Missing dates cannot
establish chronology. Note frequency cannot establish personal trust."""


PAIR = re.compile(
    r"(?:(?:how )?(?:do|did|might|could) (.+?) and (.+?) (?:know|meet|have met) (?:one another|each other)"
    r"|how are (.+?) and (.+?) (?:connected|linked|related)"
    r"|(?:what is|what's|show me) the (?:connection|link|path) between (.+?) and (.+))", re.I)
LINKED = re.compile(
    r"(?:(?:do I know anyone|who (?:is|is potentially|might be)|who do I know (?:who is )?)\s*"
    r"(?:linked|connected|related) to|who (?:knows|might know)|who does (.+?) know$) *(.+)?", re.I)
PERSON = [
    (r"what (?:does|do|did) (.+?) (?:like|enjoy)|what (?:is|was) (.+?) interested in", ('likes',)),
    (r"where did I meet (.+)", ('met',)),
    (r"how did I meet (.+)", ('met', 'relationship')),
    (r"how do I know (.+)", ('met', 'relationship', 'email_context', 'email_topic')),
    (r"what (?:does|do) (.+?) speciali[sz]e in", ('specialism', 'role', 'work')),
    (r"where did (.+?) study|where was (.+?) educated", ('education',)),
    (r"where (?:does|do) (.+?) (?:currently work|work now)", ('employer',)),
    (r"where (?:does|do|did) (.+?) work|where has (.+?) worked", ('employer', 'former', 'affiliation')),
    (r"what (?:did we|did I|have we|have I) (?:discuss(?:ed)?|talk(?:ed)? about) with (.+)", ('discussion','email_context','email_topic')),
    (r"what (?:did I email|have I emailed) (.+) about", ('email_context','email_topic')),
    (r"what (?:can|could|might) (.+?) help me with", lookup.HELP),
    (r"(?:tell me about|what do I know about|who is(?! interested in | an expert in )|remind me about) (.+)", ()),
]


class AmbiguousPerson(ValueError):
    def __init__(self,people,question,span):
        super().__init__('Which person? ' + ', '.join(p['name'] for p in people))
        self.questions={p['id']:question[:span[0]]+str(p['id'])+question[span[1]:] for p in people}


class Session:
    """Reuse graph indexes only while the same connection sees an unchanged ledger."""
    def __init__(self, db):
        self.db = db
        self._stamp = self._network = None
        self.clear()

    def clear(self):
        self.ids = []
        self.focus = self.version = None

    def revision(self):
        return self.db.total_changes,self.db.execute("PRAGMA data_version").fetchone()[0]

    def network(self):
        if self.db.in_transaction:
            return graph.build(self.db)
        stamp = self.revision()
        if self._stamp != stamp:
            self._network = None
            self._network = graph.Prepared(self.db)
            self._stamp = stamp
        return self._network

    def answer(self, question, previous=None, **kwargs):
        stamp = self.revision()
        if self.version is not None and self.version != stamp:
            self.clear()
            previous = None
        trace = kwargs.setdefault('trace',{})
        try:
            focus = self.focus if previous is None else previous
            text,scope,preserve = dialogue.rewrite(question,self.ids,focus)
            reply,subject = answer(self.db,text,focus,network=self.network,scope=scope,**kwargs)
        except Exception:
            self.clear()
            raise
        shown = trace.get('ids',[])
        if not shown or self.db.in_transaction or stamp!=self.revision():
            self.clear()
            return reply,None
        if not preserve or subject not in self.ids:
            self.ids = shown
        self.version,self.focus = stamp,subject
        return reply,subject


def answer(db, question, previous=None, *, related=False, trace=None, network=None, scope=None, cards=None):
    """Return the response and a single unambiguous subject for a follow-up."""
    if trace is None:
        trace = {}
    trace.update(route='profile lookup',models=[],ids=[])
    def network_data():
        trace['route'] = 'relationship graph'
        return network() if network else graph.build(db)
    text = ' '.join(question.strip().rstrip('?.!').replace('’', "'").split())
    if not text:
        raise ValueError('Ask a question')
    result = intelligence.answer(db,text,trace['ids'])
    if result is not None:
        trace['route'] = 'dated activity' if intelligence.STRONG.fullmatch(text) else 'affiliation history'
        return result, trace['ids'][0] if len(trace['ids'])==1 else None
    intro = re.fullmatch(r"(?:who (?:could|can|might) introduce me to|how (?:do|can) I get (?:an introduction|introduced) to|best introduction to) (.+)", text, re.I)
    if intro:
        return graph.introduction_report(network_data(), intro[1]), None
    pair = PAIR.fullmatch(text)
    if pair:
        first, second = (part for part in pair.groups() if part)
        return graph.explain(network_data(), first, second), None
    linked = LINKED.fullmatch(text)
    if linked:
        target = linked[1] or linked[2]
        if not target:
            raise ValueError('Give a name or company')
        if target.lower() in ('he', 'she', 'they', 'him', 'her', 'them'):
            if not previous:
                raise ValueError('Which person do you mean?')
            target = str(previous)
        return graph.explain(network_data(), target), None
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
        if len(people)==1 and not name.isdecimal() and len(name.split())==1:
            alternatives=[k for k,full in db.execute('SELECT id,name FROM active_contacts')
                          if k!=people[0]['id'] and full.split()[0].casefold()==name.casefold()]
            people.extend(lookup.describe(db,k) for k in alternatives)
        if len(people) > 1:
            raise AmbiguousPerson(people,text,match.span(match.lastindex))
        if not people:
            return 'No matching contact.', None
        person = people[0]
        if kinds == lookup.HELP and person['status']:
            return person['status'] + '. No outreach suggestion.', None
        if kinds:
            if kinds == ('employer',):
                from .affiliations import latest_checks
                person['entries'] = latest_checks(person['entries'])
            person['entries'] = [item for item in person['entries'] if item['kind'] in kinds]
            if not person['entries']:
                return f"No matching detail recorded for {person['name']}.", person['id']
        trace['ids'] = [person['id']]
        if cards is not None:
            cards.extend(people)
        return lookup.render(people), person['id']
    text = re.sub(r"^(?:who do I know (?:who |that )?|do I know anyone (?:who |that )?)",
                  "Who ", text, flags=re.I)
    text = re.sub(r"^who (?:used to work|has previously worked) (?:at|for) ", "Who worked at ", text, flags=re.I)
    text = re.sub(r"^who (?:could|can) I ask about ", "Who can help with ", text, flags=re.I)
    text = re.sub(r"^who (?:can|could) help me (?:to )?(?:find|understand) ",
                  "Who can help with ", text, flags=re.I)
    trace['route'] = 'field and keyword search'
    kinds,_ = lookup.parse(text)
    expertise = kinds in (lookup.HELP,('specialism',))
    if expertise and re.search(r'\b(not|without|except|excluding|never)\b',text,re.I):
        trace['route'] = 'unsupported exclusion'
        return 'Please ask for one positive area of expertise.',None
    people = lookup.find(db,text,scope=scope)
    unavailable = False
    if not people and expertise and (related or re.search(r'\b[A-Z]{2,5}$',text)):
        from . import semantic
        def score(topic, values):
            values_scored = semantic.similarity(topic,values)
            trace['models'].append('MiniLM')
            trace['route'] = 'related expertise'
            return values_scored
        try:
            people = semantic.find(db,text,score if related else None,scope=scope)
        except semantic.ModelUnavailable:
            if related != 'auto':
                raise
            unavailable = True
            trace['route'] = 'field search · local encoder unavailable'
    if people and any(e.get('match')=='initials' for e in people[0]['entries']):
        trace['route'] = 'unique initials'
    if scope is not None:
        positions = {key:i for i,key in enumerate(scope)}
        people.sort(key=lambda p:positions[p['id']])
        trace['route'] = 'within previous results · '+trace['route']
    trace['ids'] = [p['id'] for p in people]
    if unavailable:
        return 'No literal match. Related expertise search is unavailable locally.',None
    if cards is not None:
        cards.extend(people)
    return lookup.render(people), people[0]['id'] if len(people) == 1 else None
