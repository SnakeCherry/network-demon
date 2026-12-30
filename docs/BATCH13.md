# Batch 13 · Conversations and local model selection

## Try a conversation

Run `uv run --locked python -m the_networker ask --explain` in the project directory.
Use the same interactive session for all turns. Use the Network tab on the
phone after refreshing the [cached app](BATCH9.md). These examples use
fictional records.

> Who do I know at Oak?
> Which of those went to North?
> Tell me about the second person.
> What does she like?
> And the first one?

The list retains the displayed order on that device. Filtering replaces the
list. Inspecting a position keeps the list and changes the current person.
The first result means the first person you saw, even if the Mac and phone
ordered their results differently. You can also use “the last one” or “the
3rd person”. Group filters cover work, education, interests and expertise.
A named person starts a new focus. Ambiguity, empty results, invalid positions
and changes of database version or phone snapshot clear stale context. The
phone's Clear chat button resets the conversation. No conversation log is
written by the retrieval session.

The Mac additionally supports [time and graph questions](BATCH12.md).
Chronology lists on Mac can be filtered. Graph explanations with multiple
paths are not selectable lists on Mac. The phone uses its local snapshot and
cannot calculate all Mac graph paths or date joins.

## How selection works

| Input | Mac CLI | Offline phone |
|---|---|---|
| Explicit name, organisation, interest or list position | Local structured retrieval | Local structured retrieval |
| Unique initials such as ML | Check terms, then expand within eligible evidence | Same priority |
| Unmatched positive expertise request | Try cached MiniLM when available | Use prepared related matches if present |
| Ambiguous person or out-of-range position | Request clarification | Request clarification |
| Unsupported exclusion or missing evidence | Decline or return no match | Decline or return no match |

The CLI first checks recorded fields. A group restriction applies before
embedding candidate expertise, so a person outside the list cannot be returned.
Restricted contacts cannot be recommended for help. An unavailable encoder
leaves ordinary retrieval usable. No generative model is involved. Speech
transcription is separate. The installed Python environment must have the
optional dependencies and cached weights to use MiniLM.

    uv run --locked python -m the_networker ask --capabilities
    uv run --locked python -m the_networker ask --literal --explain "Who can help with ML?"
    uv run --locked python -m the_networker ask --explain "Who can help with photovoltaics?"

--literal disables embedding. --semantic requests an explicit error if
an encoder is needed but unavailable. --explain reports the route and actual
successful model use. The Python library keeps deterministic retrieval by
default. Pass related='auto' for CLI-equivalent selection.

## Prepare related terms for the phone

This step is optional. Use a private UTF-8 text file with one positive
expertise topic per line, for example photovoltaics or town planning.
Do not place private exports or topic lists in the public repository.

    uv run --locked python -m the_networker mobile-export ~/Downloads/nd-people-13.json --topics ~/Downloads/topics.txt

Choose a new filename and load the JSON via Files on the phone. Literal
matches and initials are checked first. On a miss, the phone can reuse
MiniLM matches calculated for the exported topics. It labels these as related
wording and shows the original evidence. It neither runs a neural model nor
sends the question anywhere. Unprepared paraphrases can still miss. Refresh
the export when profiles, restrictions or desired topics change. A filtered
mobile group can reuse only the exported matches within it. The Mac can
recompute scores over that subset. The snapshot is plaintext and may now
include the matching topic strings.

## Findings and limitations

[Complex Sequential Question Answering](https://arxiv.org/abs/1801.10314)
motivated treating list membership as explicit state. [QuReTeC](https://arxiv.org/abs/2005.11723)
motivated selective reuse of earlier context. [Adaptive-RAG](https://arxiv.org/abs/2403.14403)
and [FrugalGPT](https://arxiv.org/abs/2305.05176) motivated escalating only
when the simpler route is insufficient. Here the routing policy is rule-based.
The system keeps ordered contact IDs and a focus ID for references. It does
not train a classifier or send contact information to a remote model.

| Test | Previous or literal | Batch 13 |
|---|---:|---:|
| Mac dialogue | 14/26 | 26/26 |
| Mobile JS dialogue | 15/26 | 26/26 |
| Mac expertise | 9/19 literal | 17/19 automatic |
| Offline mobile expertise | 9/19 ordinary | 17/19 with prepared topics |

The [fixed dialogue](../benchmarks/dialogue13.json) uses five synthetic profiles,
including a restricted contact and an out-of-group match. It checks exact
ordered IDs and a required text fragment, including five expected deferrals.
[Before](../benchmarks/dialogue13_before.jsonl) and [after](../benchmarks/dialogue13_after.jsonl)
measure the Mac and mobile JS engines. The final app also passed all 26
turns in network-disabled Brave at 390 × 844, with a simulated microphone.
No physical phone or personal contact data was tested.

The [expertise workload](../benchmarks/routing13.jsonl) repeats Batch 12's 13
positive and six unrelated questions. Both automatic Mac and prepared mobile
returned 11 correct top results and all six correct abstentions. Language
technology and bookkeeping remained unanswered. Mac made 16 embedding calls,
including the six unrelated topics. Three prompts bypassed the model. The
first call took 7.48 seconds, later calls about 8–11 ms. Automatic selection
matched the previous explicitly enabled model's score and call count.
On this small fixture, the prepared export took 124 ms with warm weights
versus under 1 ms for a plain export. Size grew from 2,738 to 3,086 bytes.
All 19 test terms were supplied at export, without answer labels. The browser
reproduced both scores offline. This measures reuse of known queries, not
generalisation to new wording. These are development cases, not independent
accuracy estimates.

## Reproduce

    uv run --locked python -m unittest
    uv run --locked python -m benchmarks.dialogue13
    node benchmarks/dialogue13.mjs
    node benchmarks/mobile9.mjs
    uv run --locked python -m benchmarks.routing13
    ND_TEST_ENCODER=1 node benchmarks/phone9.cjs

The final two commands use cached MiniLM. The last also requires the
[Batch 9 browser driver](BATCH9.md). Omit ND_TEST_ENCODER to test browser
dialogue and capture without model weights.
