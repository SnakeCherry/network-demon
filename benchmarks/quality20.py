"""Frozen fictional profile benchmark. Run uv run --locked python -m benchmarks.quality20 [--baseline].

Only the other person's claims are scored. Each turn is (days since start,
speaker, text). Each expected fact is (kind, value, allowed evidence lines).
A trailing True means it is an inference or episode requiring review.
Topic mentions, import metadata and identity suggestions are out of scope.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
import hashlib
import json
import os
from pathlib import Path
import time

from network_demon import intake, whatsapp

KINDS = {'likes', 'past_interest', 'role', 'employer', 'former', 'experience',
         'shared_plan', 'specialism'}

# A = contact, B = owner. Each example is a new contact and conversation.
CASES = [
    ([(0,'B','How are things at the office?'),
      (0,'A','I work at North Quay.'),
      (0,'A','I am an architect.')],
     [('employer','North Quay',[2]), ('role','architect',[3])]),

    ([(0,'A','What did you end up doing after uni?'),
      (0,'B','I work at Lumen. I am a teacher.'),
      (0,'A','I landed a job as a sound engineer at Maple Audio.')],
     [('role','sound engineer',[3]), ('employer','Maple Audio',[3])]),

    ([(0,'B','Do you and your brother work together?'),
      (0,'A','No, he is an accountant at Windmill.'),
      (0,'A','My job title is copywriter.')],
     [('role','copywriter',[3])]),

    ([(0,'A','I used to work at Kite.'),
      (0,'B','Where are you based these days?'),
      (1,'A','My new employer is Copper Road.')],
     [('former','Kite',[1]), ('employer','Copper Road',[3])]),

    ([(0,'A','I love rowing.'),
      (0,'B','Are you at the boathouse next season?'),
      (170,'A','I stopped enjoying rowing months ago.')],
     [('past_interest','rowing',[3])]),

    ([(0,'B','Another evening at the studio?'),
      (0,'A','Pottery is the highlight of my week!'),
      (9,'A','Just signed up for another pottery class. Cannot wait.')],
     [('likes','pottery',[2,3],True)]),

    ([(0,'A','I really enjoy painting.'),
      (0,'B','I prefer tennis.'),
      (4,'A','My favourite hobby is birdwatching.')],
     [('likes','painting',[1]), ('likes','birdwatching',[3])]),

    ([(0,'B','Could you help me with my web app?'),
      (1,'A','I specialise in accessibility.'),
      (1,'B','That would be perfect.')],
     [('specialism','accessibility',[2])]),

    ([(0,'B','The workshop was a bit chaotic.'),
      (0,'A','We both survived it though! Glad we went together.')],
     [('experience','workshop',[2],True)]),

    ([(0,'B','Found a photo from the trip we took together.'),
      (1,'A','That trip with you was the best part of last summer.')],
     [('experience','trip',[1,2],True)]),

    ([(0,'A','Shall we meet for coffee on Friday?'),
      (0,'B','Sure!')],
     [('shared_plan','coffee',[2],True)]),

    ([(0,'B','Free for lunch at the harbour next Wednesday?'),
      (0,'A','Count me in. I will get us a table for two.')],
     [('shared_plan','lunch',[2],True)]),

    ([(0,'B','I work at Dawn Books. I enjoy coding.'),
      (0,'A','Lovely to hear that. How long have you been there?')], []),

    ([(0,'A','My housemate loves skiing and works as a nurse.'),
      (2,'B','I think I met her last autumn.')], []),

    ([(0,'B','How was the evening?'),
      (0,'A','We went to the theatre. My dad chose the play.'),
      (0,'B','Sorry I could not come with you two.')], []),

    ([(0,'A','Shall we go climbing tomorrow?'),
      (0,'B','I wish I could, but I am away.'),
      (0,'A','Another time then.')], []),

    ([(0,'A','Could you proofread this example bio?'),
      (0,'A','“I work at River House. I love cooking.”'),
      (0,'B','Looks fine for a fictional character.')], []),

    ([(0,'A','I might apply to be a researcher at Plum Labs.'),
      (0,'B','Good luck!'),
      (35,'A','Decided against applying in the end.')], []),
]


def key(kind, value):
    return kind, ' '.join(value.casefold().strip(' .!?').split())


def evaluate(extract):
    counts = Counter()
    misses = []
    start = time.monotonic()
    for idx,(turns,labels) in enumerate(CASES,1):
        days = [(date(2025,1,1)+timedelta(days=t[0])).isoformat() for t in turns]
        def lines(who):
            return [(days[i],i+1,text) for i,(_,s,text) in enumerate(turns) if s==who]
        gold = {key(k,v):(support,bool(flag and flag[0])) for k,v,support,*flag in labels}
        actual = {key(k,v):detail for (k,v),detail in extract(lines('A'),lines('B')).items()
                  if k in KINDS}
        hits = gold.keys() & actual.keys()
        extra = actual.keys() - gold.keys()
        missed = gold.keys() - actual.keys()
        counts.update(chats=1, gold=len(gold), correct=len(hits), extra=len(extra),
                      missed=len(missed), exact=int(not missed and not extra),
                      negatives=int(not gold), abstained=int(not gold and not actual))
        if extra or missed:
            misses.append(dict(case=idx,extra=sorted(extra),missed=sorted(missed)))
        for fact,(day,line,state) in actual.items():
            supported = fact in hits and line in gold[fact][0] and days[line-1]==day
            counts.update(aligned=int(supported), pending=int(state=='pending'),
                          pending_correct=int(state=='pending' and fact in hits),
                          accepted=int(state=='accepted'),
                          unsafe_auto=int(state=='accepted' and
                                          (not supported or gold[fact][1])))
    tp = counts['correct']
    return dict(**counts, precision=round(tp/max(1,tp+counts['extra']),3),
                recall=round(tp/counts['gold'],3),
                seconds=round(time.monotonic()-start,2),errors=misses)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',action='store_true')
    args=parser.parse_args()
    print('cases',hashlib.sha256(json.dumps(CASES).encode()).hexdigest(),flush=True)
    print('current rules',json.dumps(evaluate(whatsapp.whole_chat)),flush=True)
    if not args.baseline:
        from network_demon import deep_chat
        binary=next(Path('/nix/store').glob('*-llama-cpp-*/bin/llama-server'),None)
        if binary:
            os.environ.setdefault('ND_SERVER',str(binary))
        with intake.worker(deep_chat.MODEL) as address:
            print(deep_chat.MODEL.name,json.dumps(evaluate(
                lambda a,b:deep_chat.enrich(address,a,b))),flush=True)


if __name__=='__main__':
    main()
