"""Fictional number-only chats. Score candidate sets separately from identity confirmation."""
from types import SimpleNamespace
from network_demon import chat_identity

INDEX=SimpleNamespace(names={1:'Harper Lee',2:'Chris West',3:'Chris North',4:'Will Young',5:'Noor Ali'})
DAY='2026-01-01'
# Incoming, outgoing, optional model selection, expected manual candidate set.
CASES=[
    ('Hello','Hi Harper!',None,[1]),
    ('My name is Noor Ali.','Nice to meet you.',None,[5]),
    ('It’s Chris here','Morning Chris!',None,[2,3]),
    ('Thanks','Hello Chris North, good to see you.',None,[3]),
    ('I’m Harper.','Hi',('self_name','Harper',DAY,1),[1]),
    ('My friend is Noor.','Tell Noor hi.',('self_name','Noor',DAY,1),[]),
    ('Hello Chris!','Hi.',('addressed_name','Chris',DAY,1),[]),
    ('My name is Chris West.','Hey Chris North!',None,[]),
    ('This is Harper.','Hi Noor!',None,[]),
    ('Forwarded: My name is Noor.','Hello',None,[]),
    ('How are you?','I am Harper.',('self_name','Harper',DAY,2),[]),
    ('Morning','Hi there!',None,[]),
    ('Noor is in class.','Will you join us?',None,[]),
    ('It’s Noor from class.','Morning',None,[5]),
    ('I am going to see Harper.','Hey!',('self_name','Harper',DAY,1),[]),
    ('Did you see Chris?', 'I met Harper.',None,[]),
]


def run():
    matched=0
    for i,(a,b,prediction,want) in enumerate(CASES,1):
        clues=chat_identity.clues(INDEX,[(DAY,1,a)],[(DAY,2,b)],[prediction] if prediction else [])
        item=dict(name='+441234567890',facts=[('phone','+441234567890')],chat_clues=clues)
        keys,bulk=chat_identity.suggest(INDEX,item)
        assert keys==want and bulk is None,(i,keys,want,bulk)
        matched+=bool(keys)
    return dict(chats=len(CASES),manual_shortlists=matched,abstained=len(CASES)-matched)


if __name__=='__main__':
    print(run())
