# Batch 12 · Which questions need a model?

[Batch 13](BATCH13.md) now enables automatic CLI routing. Use --literal to disable embeddings.

The Mac can answer typed questions over accepted records with no inference
server or model installed. These commands show supported patterns and report
which models actually ran during the current question.

    uv run --locked python -m the_networker ask --capabilities
    uv run --locked python -m the_networker ask --explain
    uv run --locked python -m the_networker ask --explain "Who worked at Oak in 2020?"
    uv run --locked python -m the_networker ask --semantic --explain "Who can help with photovoltaics?"

Use interactive mode for follow-ups. Add --db before ask to select another
ledger. The mobile app retains its [Batch 9 subset](BATCH9.md). This release
changes the Mac CLI. The method report describes the current answer. Earlier
processing of a voice note or image may have used separate models.

## Question guide

| Example | Required computation | Evidence boundary |
|---|---|---|
| What does Jo like? Where do they work? | Local profile and single-subject context | Namesakes need clarification. |
| Who attended both River and North? | Intersection by contact ID | Both education facts suffice, even undated. |
| Who from River subsequently went to North? | Strict interval ordering | A recorded end must precede the next start. |
| Who worked at Oak in 2020-04? | Month overlap | Unknown or ambiguous periods are counted separately. |
| How are Jo and Ben connected? | Graph traversal and interval comparison | Shared context alone supports a possible link. |
| Who could introduce me to Ben? | Directed recorded connections and offers | A route cannot establish willingness. |
| Who is my strongest connection in robotics? | Topic match and recency-weighted activity | Measures recorded activity only. |
| Who can help with ML? | Literal search or unique initials | Ambiguous expansions are withheld. |
| Who can help with photovoltaics? | Optional local MiniLM if only related wording is recorded | Similarity is a lead. Check the quoted evidence. |
| A spoken version of any question | Local Whisper transcription, then normal retrieval | Typing skips transcription. |
| Who will definitely recommend me? | Unknown | Neither graph traversal nor a language model can verify future intent. |

No generative model is called for these answers. --semantic opts into related
expertise retrieval for supported help and specialism prompts. Exact phrases,
unique initials, unsupported fields and some compound queries bypass embeddings.
No answer can reflect facts that have never been recorded. Unsupported phrasing
may fall back to keyword search. Check the reported method before interpreting
a missing result. For model installation see [Batch 7](BATCH7.md).

## Research and design

[Allen's interval algebra](https://doi.org/10.1145/182.358434) informed the
strict before relation. We compare every recorded pair of stints. If the
latest possible end precedes the earliest next start, order is definite.
Overlapping year boundaries may be indeterminate. Separate tests enumerate
possible months, including mixed month and year precision. An import timestamp
cannot fill a missing stint. [Saxena et al.](https://aclanthology.org/2021.acl-long.520/)
motivated evaluating time lookups, intersections and sequence questions
separately.

[Gilbert and Karahalios](https://doi.org/10.1145/1518701.1518736) studied
multiple signals for tie strength. [Saramäki et al.](https://arxiv.org/abs/1204.5602)
studied communication patterns over time. The Networker has sparse personal
notes. It ranks eligible matching profiles by the sum of 2^(-age in days / 365)
over distinct accepted note days through today UTC. One year is a product
heuristic with no calibration against real friendships. All ties at the top
are shown. Held and blocked profiles are excluded. Imported facts can establish
topic relevance but contribute no activity days. Recording dates can differ
from meeting dates. Results reflect activity across the profile, including
notes about other subjects. Former employers can match and are labelled.

## Results

The [frozen workload](../benchmarks/batch12.py) ran on fictional data at 1b1833c
and after the changes. All eight new prompts passed, up from zero. These cover
three intersection or order cases, three date filters and two activity
questions. The checks score inclusion and exclusion of named people. Tests
also cover repeated stints, duplicate days, future dates, uncertain endpoints,
holds, corrections and changes committed by another connection.

| People | Previous first / subsequent median (ms) | Session first / subsequent median (ms) | Session peak MiB |
|---:|---:|---:|---:|
| 1,000 | 6.386 / 6.710 | 6.497 / 0.017 | 31.4 |
| 10,000 | 66.049 / 69.761 | 65.545 / 0.021 | 54.3 |
| 100,000 | 910.603 / 889.389 | 805.115 / 0.016 | 289.3 |

Each process loaded an in-memory ledger with one company claim per person,
ten people per company. Timings cover six different short pair questions in
one process, excluding fixture setup and terminal output. The median covers
the last five. These are small-component traversals. Large hubs, ranking,
date joins and full searches have different costs. Interactive graph queries
reuse indexes until SQLite reports a change. One-shot commands rebuild them.
The session retains the graph in RAM. [Before](../benchmarks/batch12_before.jsonl)
and [after](../benchmarks/batch12_after.jsonl) contain raw measurements.

On [19 existing expertise cases](../benchmarks/models12.jsonl), deterministic
search got 3 of 13 positive first results and all 6 correct abstentions.
Enabling MiniLM recovered 8 more positives with the same 6 abstentions.
Three questions bypassed the encoder. Sixteen invoked it, including all
six negative controls. Language technology and bookkeeping still missed.
The first embedding call took 8.04 seconds including startup. Subsequent
calls took roughly 7–9 ms on this Mac. The fixtures were visible during
development. No real-world precision or relationship-strength claim follows.

## Reproduce

    uv run --locked python -m unittest
    uv run --locked python -m benchmarks.batch12
    for n in 1000 10000 100000; do uv run --locked python -m benchmarks.batch12 "$n"; done
    uv run --locked python -m benchmarks.models12
    uv run --locked python -m benchmarks.models12 --semantic

The last command requires the cached local encoder. No personal contact
exports, production ledger or remote model service are needed.
