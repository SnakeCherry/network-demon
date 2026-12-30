"""Synthetic self-report benchmark. Run with uv run --locked python -m benchmarks.chat16."""
import json, os, subprocess, inspect
from the_networker import intake

cases = [
    ('I work at Oak.', 'affiliation', 'Oak'),
    ('My sister works at Oak.', '', ''),
    ('I might join Oak.', '', ''),
    ('I love tennis.', 'interest', 'tennis'),
    ('I no longer play tennis.', '', ''),
    ('I specialise in robotics.', 'specialism', 'robotics'),
    ('I am a designer.', 'role', 'designer'),
    ('He said "I work at Oak".', '', ''),
    ('I studied at Durham University.', 'education', 'Durham University'),
    ('If I worked at Oak I would move.', '', ''),
]

def evaluate(model):
    correct = false = missed = 0
    with worker(model) as address:
        for sentence, kind, value in cases:
            prompt = ('Extract only explicit positive facts about the speaker. Ignore plans, quotes, '
                      'negation and third parties. Return JSON {"kind":"","value":""} for none. '
                      'Kinds: affiliation, interest, specialism, role, education. Copy the exact noun phrase. '
                      + sentence)
            with closing(PrivateConnection(address, 90)) as conn:
                conn.request('POST','/v1/chat/completions',json.dumps(dict(
                    messages=[dict(role='user',content=prompt)], temperature=0,max_tokens=100,
                    response_format=dict(type='json_object'))),{'Content-Type':'application/json'})
                result = json.load(conn.getresponse())
                item = json.loads(result['choices'][0]['message']['content'])
                if (item.get('kind'), item.get('value')) == (kind,value):
                    correct += 1
                elif item.get('value'):
                    false += 1
                else:
                    missed += 1
    print(model.name,dict(correct=correct,false=false,missed=missed))

if __name__ == '__main__':
    # Only this synthetic fixture and worker code cross the SSH connection.
    source = '''import json, os, socket, subprocess, http.client, tempfile, time
from contextlib import closing, contextmanager
from pathlib import Path
cases = ''' + repr(cases) + '\n'
    source += inspect.getsource(intake.PrivateConnection)+inspect.getsource(intake.worker)+inspect.getsource(evaluate)
    remote = source + """
os.environ['ND_SERVER']=str(Path.home()/'evidence-kit/llama.cpp/build/bin/llama-server')
evaluate(Path.home()/'evidence-kit/models/qwen3-vl-4b/Qwen3VL-4B-Instruct-Q8_0.gguf')
"""
    subprocess.run(['ssh','-o','BatchMode=yes','spark','uv run --no-project --python 3.13 python -B -'],input=remote,text=True,check=True)
    exec(source+'\nevaluate(model)',{'model':intake.TEXT})
