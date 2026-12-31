"""Preserve a position as one qualified fact when independent fields would deduplicate."""
from collections import defaultdict
from . import affiliations

FIELDS={'role','employer','former','education'}


def normalize(value):
    return ' '.join(value.casefold().split()).rstrip('.!?')


def groups(rows):
    """Input tuples carry the row index, person, one evidence witness, kind and approved value."""
    grouped=defaultdict(list)
    for index,person,witness,kind,value in rows:
        if kind in FIELDS and witness is not None:
            grouped[person,witness].append((index,kind,value))
    for (person,_),entries in grouped.items():
        titles=[row for row in entries if row[1]=='role']
        places=[row for row in entries if row[1]!='role']
        if len(titles)==len(places)==1:
            yield person,places[0],titles[0]


def matching(db,person,org,title):
    """Return BOTH source references from the same previously confirmed position."""
    _,kind,name=org
    _,_,role=title
    for key,value,role_key,prior in db.execute("""SELECT org.id,org.value,t.id,t.value FROM claims org
          JOIN claims t ON org.contact=t.contact AND org.source=t.source
          WHERE org.contact=? AND org.kind=? AND t.kind='role'
          AND org.state='accepted' AND t.state='accepted'
          AND (org.source LIKE 'position:%' OR org.source LIKE 'export:position:%'
               OR org.source LIKE 'workcheck:%' OR org.source LIKE 'public:position:%')
          AND (SELECT count(*) FROM claims s WHERE s.source=org.source AND s.contact=org.contact
               AND s.state='accepted' AND s.kind IN ('education','role','employer','former'))=2""",
          (person,kind)):
        if normalize(name)==normalize(value) and affiliations.role_key(normalize(role))==affiliations.role_key(normalize(prior)):
            return key,role_key
    return None


def pairings(db,rows):
    """Map each qualified field to its partner and an existing source if the whole tuple matches."""
    linked={}
    for person,org,role in groups(rows):
        refs=matching(db,person,org,role) or (None,None)
        linked[org[0]]=(role[0],refs[0])
        linked[role[0]]=(org[0],refs[1])
    return linked
