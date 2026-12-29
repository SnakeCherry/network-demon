"""Exact review suggestions on short, fictional chat messages."""
import os
from pathlib import Path
from network_demon import intake, chat_model

CASES=[
    ('I have rowing practice at six.', 'rowing practice'),
    ('We went to the jazz festival yesterday.', 'jazz festival'),
    ('Our debating tournament starts tomorrow.', 'debating tournament'),
    ('I am making a short film.', 'short film'),
    ('We finished the robotics project!', 'robotics project'),
    ('I booked the table.', None),
    ('I will be there soon.', None),
    ('My friend said "I love climbing".', None),
    ('Are we going to badminton?', None),
    ('I might go skiing.', None),
    ('I wrote a paper on marine biology.', 'marine biology'),
    ('We are at the station.', None),
]
if __name__=='__main__':
    binary=next(Path('/nix/store').glob('*-llama-cpp-*/bin/llama-server'),None)
    if binary:
        os.environ.setdefault('ND_SERVER',str(binary))
    rows=[('2026-01-01',i,text) for i,(text,_) in enumerate(CASES) if chat_model.candidate(text)]
    expected={(i,'discussion',v) for i,(_,v) in enumerate(CASES) if v}
    with intake.worker(intake.TEXT) as address:
        actual={(i,k,v.casefold()) for k,v,d,i in chat_model.propose(address,rows)}
    print('Exact',len(expected & actual),'extra',actual-expected,'missing',expected-actual)
