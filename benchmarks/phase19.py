"""Whole-chat development set, using fictional two-person chats.

Run uv run --locked python -m benchmarks.phase19 from mvp. Score current interest state,
individual dated transitions, recurring topics and review-only experiences.
The date is the date of supporting evidence, not a guessed event date.
"""
import json
from collections import Counter
from datetime import date, timedelta

from the_networker import whatsapp

KINDS = {'experience', 'recurring', 'likes', 'past_interest', 'relationship_event'}
# Each example contains (day offset, text) and (kind, value, 1-based evidence line).
CASES = {
    'explicit': ([(0, 'I really love hiking.')], [('likes', 'hiking', 1)]),
    'ended': ([(0, 'I used to enjoy running.')], [('past_interest', 'running', 1)]),
    'change': ([(0, 'I love swimming.'), (30, 'See you soon.'), (120, 'I no longer like swimming.')],
               [('past_interest', 'swimming', 3)]),
    'resumed': ([(0, 'I used to like hiking.'), (200, 'I enjoy hiking!')], [('likes', 'hiking', 2)]),
    'same_day_change': ([(0, 'I love running.'), (0, 'I no longer enjoy running.')],
                        [('past_interest', 'running', 2)]),
    'separate_interests': ([(0, 'I enjoy hiking.'), (22, 'I used to like swimming.')],
                           [('likes', 'hiking', 1), ('past_interest', 'swimming', 2)]),
    'two_dates': ([(0, 'Tennis starts at six.'), (21, 'Tennis is cancelled.')],
                  [('recurring', 'Tennis', 2)]),
    'synonyms': ([(0, 'Where is the camera?'), (11, 'Lightroom crashed.')],
                 [('recurring', 'Photography', 2)]),
    'multiple_sessions': ([(0, 'Music tonight?'), (5, 'That piano is old.'), (67, 'The guitar broke.')],
                          [('recurring', 'Music', 3)]),
    'cinema': ([(0, 'We went to the cinema together.')], [('experience', 'cinema', 1)]),
    'sport': ([(0, 'We played tennis together.')], [('experience', 'tennis', 1)]),
    'thanks': ([(0, 'Thanks for coming to the concert with me.')], [('experience', 'concert', 1)]),
    'topic_then_play': ([(0, 'Tennis on Saturday?'), (2, 'Thanks for playing together yesterday!')],
                        [('experience', 'tennis', 2)]),
    'topic_then_event': ([(0, 'Concert tomorrow?'), (2, 'Thanks for coming with me yesterday!')],
                         [('experience', 'concert', 2)]),
    'friendship': ([(0, 'We became friends.')], [('relationship_event', 'became friends', 1)]),
    'changes': ([(0, 'We lost touch.'), (365, 'We reconnected.')],
                [('relationship_event', 'lost touch', 1), ('relationship_event', 'reconnected', 2)]),
    'same_day': ([(0, 'Tennis?'), (0, 'Tennis at six.'), (0, 'Bring the tennis balls.')], []),
    'invitation': ([(0, 'Should we go to the cinema together?')], []),
    'cancelled': ([(0, 'Tennis on Saturday?'), (1, 'Sorry, I can’t make it.')], []),
    'distant': ([(0, 'Tennis on Saturday?'), (90, 'Thanks for playing together yesterday!')], []),
    'ambiguous': ([(0, 'Tennis or football?'), (2, 'Thanks for playing together yesterday!')], []),
    'other_people': ([(0, 'My friends played tennis together.'), (1, 'They became friends.')], []),
    'quote': ([(0, 'Alex said “I love hiking.”'), (1, 'Forwarded: We played tennis together.')], []),
    'negation': ([(0, 'We never became friends.'), (3, 'We did not go to the cinema together.')], []),
    'counterfactual': ([(0, 'I wish we played tennis together.'), (2, 'If only we reconnected.')], []),
    'silence': ([(0, 'Hello!'), (700, 'How are you?')], []),
}


# Separate paraphrase and correction cases. Keep these scores distinct from development.
CHALLENGE = {
    'enthusiasm': ([(0, 'I’m really into photography.')], [('likes', 'photography', 1)]),
    'new_hobby': ([(0, 'I absolutely love cooking!')], [('likes', 'cooking', 1)]),
    'changed_mind': ([(0, 'I love hiking.'), (50, 'I don’t enjoy hiking anymore.')],
                     [('past_interest', 'hiking', 2)]),
    'switch': ([(0, 'I used to play rugby.'), (60, 'I really enjoy swimming.')],
               [('past_interest', 'rugby', 1), ('likes', 'swimming', 2)]),
    'exam_season': ([(0, 'Any revision tips?'), (10, 'Almost done.'), (45, 'My exams are over!')],
                    [('recurring', 'Exams', 3)]),
    'recollection': ([(0, 'That concert we went to together was brilliant.')], [('experience', 'concert', 1)]),
    'match': ([(0, 'I loved playing rugby with you!')], [('experience', 'rugby', 1)]),
    'renewal': ([(0, 'I’m so glad we reconnected.')], [('relationship_event', 'reconnected', 1)]),
    'wrong_chat': ([(0, 'We played tennis together.'), (0, 'Oops, wrong chat!')], []),
    'dream': ([(0, 'We played tennis together in my dream.')], []),
    'vicarious': ([(0, 'My sister told me she loves tennis.')], []),
    'plans': ([(0, 'Fancy a concert tomorrow?'), (1, 'Sold out, sadly.'), (2, 'Thanks for trying!')], []),
    'denial': ([(0, 'It’s a lie that we lost touch.')], []),
    'hypothesis': ([(0, 'Imagine if we became friends.')], []),
}


# Mark outgoing turns explicitly. Historically the baseline saw incoming turns only.
OUTGOING = {
    'own_preferences': ([(0, 'I love photography.', 'out'), (1, 'Cool!')], []),
    'own_claims': ([(0, 'We became friends.', 'out'), (1, 'OK.')], []),
    'own_followup': ([(0, 'Tennis tomorrow?'), (2, 'Thanks for playing together yesterday!', 'out')], []),
    'own_repetition': ([(0, 'Rugby training?', 'out'), (45, 'Rugby training is at six.')], []),
    'invited': ([(0, 'Tennis tomorrow?', 'out'), (2, 'Thanks for playing together yesterday!')],
                [('experience', 'tennis', 2)]),
    'intervening_cancel': ([(0, 'Tennis tomorrow?'), (0, 'Let’s cancel.', 'out'),
                            (2, 'Thanks for playing together yesterday!')], []),
    'intervening_offer': ([(0, 'Concert tomorrow?', 'out'), (0, 'Cinema tonight?', 'out'),
                           (2, 'Thanks for coming with me yesterday!')], []),
    'two_speakers': ([(0, 'I love climbing.'), (1, 'I used to enjoy climbing.', 'out')],
                     [('likes', 'climbing', 1)]),
}


def score(extract, cases=CASES):
    count = Counter()
    errors = {}
    for name, (messages, labels) in cases.items():
        rows = [((date(2024, 1, 1) + timedelta(days=offset)).isoformat(), line, body)
                for line, (offset, body, *_) in enumerate(messages, 1)]
        incoming = [r for r,m in zip(rows, messages) if len(m)==2]
        outgoing = [r for r,m in zip(rows, messages) if len(m)==3]
        expected = {(kind, value.casefold(), rows[line-1][0], line,
                     'accepted' if kind in ('likes', 'past_interest') else 'pending')
                    for kind, value, line in labels}

        def outputs(items, sent):
            prediction = extract(items, sent) if sent and extract is not whatsapp.extract else extract(items)
            return {(k, v.casefold(), day, line, state)
                    for (k, v), (day, line, state) in prediction.items() if k in KINDS}

        actual = outputs(incoming, outgoing)
        count['order_stable'] += actual == outputs(incoming[::-1], outgoing[::-1])
        count['correct'] += len(expected & actual)
        count['extra'] += len(actual - expected)
        count['missed'] += len(expected - actual)
        count['exact_chats'] += expected == actual
        count['negatives'] += not expected
        count['abstentions'] += not expected and not actual
        if expected != actual:
            errors[name] = dict(missed=sorted(expected - actual), extra=sorted(actual - expected))
    hits = count['correct']
    return dict(chats=len(cases), **count,
                precision=round(hits / max(1, hits+count['extra']), 3),
                recall=round(hits / max(1, hits+count['missed']), 3), errors=errors)


if __name__ == '__main__':
    from the_networker import chat_memory
    for name, extract in [('baseline', whatsapp.extract), ('whole_chat', chat_memory.extract)]:
        for suite, cases in [('development', CASES), ('challenge', CHALLENGE), ('outgoing', OUTGOING)]:
            print(json.dumps(dict(method=name, suite=suite, **score(extract, cases))))
