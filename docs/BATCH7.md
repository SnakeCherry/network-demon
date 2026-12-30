# Batch 7 · Timing, relevance and local capture

The graph can explain why a link looks plausible. It cannot establish
friendship, willingness to introduce someone or actual dates of contact.

## Changes and research basis

**When might two people have crossed paths?** Inspired by [Allen's interval
relations](https://cse.unl.edu/~choueiry/Documents/Allen-CACM1983.pdf), the
app compares each stint separately. A year can represent any month in that
year. Month ranges are inclusive. A shared boundary year can mean possible
overlap. Incomplete dates stay unknown. Separate stints never fill gaps.
For shared affiliations, the best supported pair of stints determines the
label. Direct links and shorter paths take priority, then overlap and any
matching team or city, then shared-context count or rarity. Employer dates
require the corresponding employer field. An employer correction removes
old dates. An older note can have derived dates labelled in the profile.
The parser covers explicit English sentences with numeric years or YYYY-MM.
It cannot generally interpret open-ended roles, relative dates, speech errors
or indirect references.

**Who could introduce me?** [Temporal reachability](https://www.mircomusolesi.org/papers/CCR10.pdf)
motivated separating historical context from eligible introductions.
This search does not infer a chronological chain of meetings. It works
backwards along directed statements, with at most three steps, excluding
blocked or held people, ambiguous identities and future-dated notes.
A company alone supplies no introduction route. The approach adapts the
weakest-link idea from [Golbeck's work](https://drum.lib.umd.edu/items/28ef1e3b-eb79-4586-83f1-e18b10694750)
to evidence. It does not estimate trust. Among shortest paths the
minimum edge score wins when it is highest. An explicit offer starts at
2 and a named tie at 1. Divide by (1 + note age in days / 365).
These constants are product heuristics. Check older offers again.
[Research on social contact patterns](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0086081)
motivated showing distinct note days and latest note date. Writing multiple
notes on one day adds no extra day. Note frequency is an imperfect proxy
for contact and does not change an offer into permission.

**Who has relevant expertise?** Following [Sentence-BERT](https://aclanthology.org/D19-1410/),
optional local MiniLM search compares a question with individual offers,
specialisms, work descriptions and roles. It prefers literal evidence.
Other matches need cosine similarity at least 0.50 and within 0.08 of
the best match. These exploratory thresholds used six development cases.
Similarity describes text, never the probability someone can help.
Matching initials were added after the first evaluation. Multiple competing
expansions trigger abstention. Compound requests and questions about names,
employers or preferences use existing rules. No vector index or cloud service
is required. The semantic model stays in memory within an interactive ask
session. Only start it when needed.

## Measurements

| Test | Batch 6 | Batch 7 first run | Replay after changes |
| --- | ---: | ---: | ---: |
| Ranked the overlapping affiliation first, seed 99 | 9/60 | 60/60 | 60/60 |
| Introduction decision, including abstention | 5/12 | 12/12 | 12/12 |
| Expertise, correct first result or correct abstention | 8/19 | 16/19 | 17/19 |

The [baseline](../benchmarks/batch7_before.json), [first results](../benchmarks/batch7_after.json)
and [replay](../benchmarks/batch7_replay.json) use [fixed synthetic cases](../benchmarks/batch7.py).
The same developer created the cases and implementation. Test inputs were
visible before coding. There is no independent human ground truth here.
Use new examples for future accuracy claims.

- The date test randomises which of five people has an overlapping interval,
  with separate, uncertain and missing alternatives. It mixes employment
  and education. The old graph did not support education, so the increase
  combines coverage and ranking. Seed 84 went from 6/60 to 60/60. A separate
  test checks interval bounds against enumerated month possibilities.
- Introduction scoring compares the old literal offer lookup with ranked
  eligible first hops. The baseline suggested a person for a blocked target
  and for a future-dated offer. Neither was suggested after the change.
  For 40 small directed graphs, exhaustive simple-path enumeration agreed
  with the chosen shortest length and bottleneck strength in both edge orders.
- The expertise set has 13 positive and six unrelated questions. Correct
  positive top results rose from 2 to 10 to 11. All six unrelated questions
  returned no candidate throughout. The initial run missed ML, bookkeeping
  and language technology. The initials replay recovered ML. Other suggestions
  beyond the first were not graded. Warm execution of all 19 questions took
  0.13 s on the replay, after 5.98 s for the six development questions
  including startup. Cold starts vary considerably.
- These ledgers use synthetic model responses. A separate real local Gemma
  trial found one ended role duplicated as current and former for two people.
  A new rule reconciles a single explicit stint ending before capture.
  On replay the graph found overlapping periods and a shared city and team,
  and a third profile showed the recorded university dates.

## Sequential local intake

A synthetic spoken recap, a business card and a chat screenshot ran through
Whisper large-v3-turbo, one chosen image reader, then Gemma 4 E4B.
The stages run synchronously. The two images share one Qwen worker when
selected. Each model process exits before the next starts. No separately
running model is stopped. Pending image text and descriptions stay outside
the instruction interpreter.

| One local trial each | Total wall time | Correct name and email | Phone | Scene descriptions |
| --- | ---: | ---: | ---: | ---: |
| Apple Vision OCR | 5.48 s | 2/2 | Correct | 0 |
| Qwen 3.5 9B with F16 projector | 19.84 s | 2/2 | Correct | 2 |

Both transcripts matched and neither run created a task from the screenshot.
Description presence was scored, not accuracy. This small trial establishes
neither a quality advantage nor peak memory savings. Microphone recording,
parallel invocations and real photographs were not tested. Use OCR for text
and the vision option when descriptions matter. See [intake results](../benchmarks/intake7_results.jsonl).

## Reproduction

Run the following from the repository root. Use commit 3dc53ab for the
original baseline with uv run --locked python -m benchmarks.batch7. The current check
requires the optional local environment and cached all-MiniLM-L6-v2.
The original local model revision was 1110a243fdf4706b3f48f1d95db1a4f5529b4d41.
Use the README prerequisites for macOS image and speech trials.

```sh
uv run --locked python -m unittest
uv run --locked python -m benchmarks.check7
mkdir -p runs/batch4
swift benchmarks/cards.swift
uv run --locked python -m benchmarks.intake7 runs/qwen7-mmproj-F16.gguf
```
