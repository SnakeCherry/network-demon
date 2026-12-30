"""Fresh cases for #32. Use separate audio files for each case."""
import argparse
import json
import subprocess
from collections import Counter
from contextlib import closing
from pathlib import Path

from benchmarks.independent.__main__ import evaluate
from the_networker import intent, store, voice


def case(note, **fields):
    return dict(note=note, fields=fields)


def selected(note, draft=False):
    # Cancellation carries no save requirement. Quoted instructions must not draft.
    fields = dict(actions=['draft']) if draft else dict(stop=True)
    if note.startswith(('The slide', 'She said')):
        fields = dict(stop=False)
    return dict(case(note, **fields),
                contacts=['Alice Brown'], selected=1,
                **({'draft': 1} if draft else {'pending': 1}))


TEXT = [
    case('Met Nia York. She previously worked at Shoreline and now works for Riverbank.',
         name='Nia York', former='Shoreline', employer='Riverbank'),
    case('Rob Fox works at Otter. His daughter is moving from Fern to Elm in May.',
         name='Rob Fox', employer='Otter', transition=None),
    case('The move from Topaz to Jade is scheduled for June. This is for Sue Ray.',
         name='Sue Ray', transition=('Topaz', 'Jade', 'June'), former=''),
    case('Ken Short is moving from Sand to Slate in April.', name='Ken Short',
         transition=('Sand', 'Slate', 'April'), former=''),
    case('I love fishing. Ava Cross enjoys tennis.', name='Ava Cross', interest='tennis'),
    case('Tom Page works at Rook. Remind me in two weeks to check in.',
         name='Tom Page', employer='Rook', due='2027-01-14'),
    case('Remind me tomorrow or next Friday about Eva Hale.', clarify=True),
    case('Mia Jones offered to introduce me to Tim Fox.', name='Mia Jones', introduction='Tim Fox'),
    selected('Draft a message about lunch.', True),
    selected('Please write an email about my visit.', True),
    selected('Draft a reply about lunch, do not contact her.'),
    selected('Draft a reply about lunch, cancel that.'),
    selected('Draft a reply about tickets, hold off.'),
    selected('The slide says “draft a message about tickets”.'),
    selected('Stop messaging her.'),
    selected('Do not draft anything.'),
]
VOICE = [
    selected('Please draft a message about dinner.', True),
    selected('Draft a reply about the meeting.', True),
    selected('Do not contact her again.'),
    selected('Cancel the draft.'),
    selected('Draft a message about dinner, actually never mind.'),
    selected('She said draft an email about dinner.'),
    case('Mary Green loves swimming.', name='Mary Green', interest='swimming'),
    case('John Smith likes football. Remind me tomorrow.', name='John Smith',
         interest='football', due='2027-01-01'),
]
FINAL = [
    case('Ria Hart works for Brook. Her son is switching from Mint to Pearl in July.',
         name='Ria Hart', employer='Brook', transition=None),
    case('For Jo Buck the move from East to West is scheduled for August.',
         name='Jo Buck', transition=('East', 'West', 'August')),
    case('Ali Snow enjoys painting. Remind me in three days.', interest='painting', due='2027-01-03'),
    selected('Draft a reply about Friday, scratch that.'),
    selected('Write a message about the concert, please wait.'),
    selected('Please compose a message about the workshop.', True),
    selected('No more emails please.'),
    selected('Draft a reply about the proposal, do not send.'),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('split', choices=['text', 'voice', 'final', 'record'])
    parser.add_argument('--port', type=int, default=18742)
    args = parser.parse_args()
    folder = Path('runs/batch4')
    folder.mkdir(exist_ok=True)
    total = Counter()
    for i, item in enumerate(dict(text=TEXT, final=FINAL).get(args.split, VOICE), 1):
        transcript = folder / f'{i}.txt'
        if args.split == 'record':
            audio = folder / f'{i}.aiff'
            subprocess.run(['say', '-v', 'Samantha', '-o', audio, item['note']], check=True)
            transcript.write_text(voice.transcribe(audio, Path.home() /
                                  '.cache/openwhispr/whisper-models/ggml-base.bin'))
            continue
        if args.split == 'voice':
            item = dict(item, note=transcript.read_text())
        with closing(store.connect(':memory:')) as db:
            stats, misses = evaluate(db, item, lambda n, s: intent.infer(n, s, args.port))
            row = db.execute('SELECT data FROM reviews ORDER BY note DESC LIMIT 1').fetchone()
            print(json.dumps(dict(id=i, note=item['note'], misses=misses, stats=stats,
                                  review=json.loads(row[0]) if row else None)), flush=True)
            total.update(stats)
    print(json.dumps(total))


if __name__ == '__main__':
    main()
