"""Synthetic local model smoke test for evolving profiles. Uses an isolated ledger."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from contextlib import closing

from the_networker import intent, lookup, store, voice


def trial(db, predict, notes):
    for i, (body, selected) in enumerate(notes, 1):
        key = store.capture(db, body, selected)
        data = store.propose(db, key, predict)
        if data['clarify'] or data['stop'] or data['actions'] != ['save']:
            raise ValueError(f'Inspect note {i}: {data}')
        store.decide(db, key, True)
    questions = [
        ('Who likes hiking and jazz?', [1]),
        ('Who can help me with robotics?', [1, 2]),
        ('Who likes sailing?', []),
        ('Who offered to introduce me to Maya Chen?', [3]),
    ]
    for question, expected in questions:
        found = lookup.find(db, question)
        print(question, lookup.render(found), sep='\n')
        assert [p['id'] for p in found] == expected
    assert not db.execute('SELECT * FROM tasks').fetchall()
    profile = lookup.people(db, 'Maya Chen')
    assert any(item['kind'] == 'discussion' and item['value'] == 'sailing'
               for item in profile[0]['entries'])
    print(lookup.render(profile))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--audio', action='store_true', help='Transcribe a synthetic follow-up on macOS')
    args = parser.parse_args()
    followup = 'She likes jazz. We discussed sailing.'
    if args.audio:
        with tempfile.TemporaryDirectory() as folder:
            audio = Path(folder) / 'followup.aiff'
            subprocess.run(['say', '-v', 'Samantha', '-o', audio, followup], check=True)
            followup = voice.transcribe(audio, Path.home() / '.cache/openwhispr/whisper-models/ggml-base.bin')
            print('Transcript', followup, flush=True)
    with closing(store.connect(':memory:')) as db:
        trial(db, lambda n, s: intent.infer(n, s, args.port), [
            ('I met Maya Chen at London Tech Week. She specialises in robotics. She loves hiking.', None),
            (followup, 1),
            ('I met Daniel Park at a conference. He works on robotics. He loves jazz.', None),
            ('I met Eva Brown through my colleague. She is my mentor. She offered to introduce me to Maya Chen.', None),
        ])


if __name__ == '__main__':
    main()
