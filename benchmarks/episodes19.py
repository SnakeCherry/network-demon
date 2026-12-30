"""Synthetic test of the optional local episode classifier."""
import os
from pathlib import Path
from the_networker import intake,episodes
binary=next(Path('/nix/store').glob('*-llama-cpp-*/bin/llama-server'),None)
if binary:
    os.environ.setdefault('ND_SERVER',str(binary))
cases=[
 ('Dinner tonight?', 'Yes, see you there!', 'shared_plan'),
 ('Tennis tomorrow?', 'Maybe another time.', 'none'),
 ('I loved the concert last night!', 'It was fun going together!', 'experience'),
 ('I went to the cinema yesterday.', 'What did you watch?', 'none'),
 ('I remember when we played tennis together.', 'That was fun!', 'experience'),
 ('We had dinner with my family.', 'Wish I could have been there.', 'none'),
 ('Meet you at the library?', 'Yes, see you there!', 'shared_plan'),
 ('We did a presentation together.', 'I enjoyed working with you.', 'experience'),
 ('I went to a concert with my brother yesterday.', 'Sounds great!', 'none'),
 ('We played rugby yesterday.', 'Who won?', 'none')]
def run(a,b):
 rows=list(episodes.windows([('2025-05-01',1,a)],[('2025-05-01',2,b)]))
 r=episodes.propose(addr,rows)
 return r[0][0] if r else 'none'
if __name__=='__main__':
 with intake.worker(intake.TEXT) as addr:
  print([(gold,run(a,b)) for a,b,gold in cases],flush=True)
