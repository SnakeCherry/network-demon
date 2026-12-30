# What makes a personal network useful?

The core decision is which person to look at first, given imperfect memories.
A useful answer shows why a person surfaced and what remains unknown. A weak
link should never become an assertion of friendship, willingness or availability.

**Decision.** Keep local inference for note interpretation. Read approved
evidence in one database snapshot. Show recorded ties first, then rank
two-step possibilities by distinct shared contexts. Keep inverse-log
weighting optional. Require identity review when a name is ambiguous.

## First-principles critique

- **Capture and recall have different costs.** Whisper and Gemma can make
  mistakes before a note is accepted. Once accepted, graph and people
  lookup do not invoke either model. Changing the language model cannot
  remove repeated database reads. No model comparison was performed here.
- **Observations are not independent votes.** Repeating a note about one
  employer should never create extra support. A shared company and a meeting
  at its office can also be correlated. Counts are an ordering heuristic,
  never a probability. The graph lacks verified employment intervals.
- **Identity is uncertain.** A unique name in a small ledger can still be
  the wrong person. Similar spellings, aliases after a merge, and vague
  pronouns remain failure modes. Keep a distinct possible-match state,
  following the decision structure in [Fellegi and Sunter](https://www.tandfonline.com/doi/full/10.1080/01621459.1969.10501049).
  Existing merges require explicit review. No likelihoods were fitted.
  Duplicate search still compares names pairwise and retrieves recent notes
  repeatedly. Measure candidate recall before narrowing that search.
- **An explanation is part of the answer.** The app exposes notes, dates
  and correction flags. It excludes a short list of generic meeting labels
  such as “work” from paths. Other vague phrases can still slip through.
  Topics remain visible on the map but do not imply acquaintance.
  Traversal returns representative shortest paths and shared neighbours.
  Longer alternative paths can be missed. The HTML export is a static
  snapshot and can go stale.

## Experiment 1 · Query execution

The original code repeatedly checked every contact for holds, loaded unused
image text and fetched corrections once per encounter. SQLite could evaluate
the contact-name function before discarding already accepted notes. We first
materialised unresolved scopes and then collected contacts, hold scopes,
paused drafts, corrections and accepted encounters in five reads. The second
step applies the decorrelation principle in [Neumann and Kemper](https://db.in.tum.de/teaching/ws2122/foundationsde/unnesting.pdf)
and the in-memory grouping approach described in [Graefe](https://www.cs.cmu.edu/~natassa/courses/15-721/papers/p73-graefe.pdf).
A savepoint gives those reads one consistent view. The trade-off is memory
proportional to accepted history. No persistent cache needs invalidation.

| People | Query | Original median ms | Filter first ms | Five reads ms | Final p95 ms |
| ---: | --- | ---: | ---: | ---: | ---: |
| 10 | Graph | 8.482 | 0.314 | 0.178 | 0.201 |
| 10 | Help | 8.388 | 0.343 | 0.201 | 0.243 |
| 25 | Graph | 136.751 | 0.954 | 0.419 | 0.509 |
| 25 | Help | 136.950 | 1.021 | 0.467 | 0.510 |
| 40 | Graph | 565.617 | 1.754 | 0.683 | 0.759 |
| 40 | Help | 565.685 | 1.815 | 0.744 | 0.835 |
| 150 | Graph | — | — | 2.639 | 2.708 |
| 150 | Help | — | — | 2.815 | 2.962 |
| 500 | Graph | — | — | 8.745 | 10.365 |
| 500 | Help | — | — | 9.464 | 9.901 |

All six comparable outputs matched in full after canonical JSON serialisation.
At 40 contacts, reads fell from 321 to five. Separate parity tests cover
global and scoped holds, blocked people, corrections and paused drafts.
The first large baseline was stopped during the 150-person workload.
No speedup is claimed at 150 or 500. These figures cover graph construction
and one help search, excluding map layout, path ranking, CLI startup, audio,
model inference and disk I/O. They do not estimate end-to-end voice latency.

Reproduce with Python 3.13.10 and SQLite 3.50.4. Run
`uv run --locked python -m benchmarks.scale` at 78cc6f3 and 12e8600, then
`uv run --locked python -m benchmarks.scale 10 25 40 150 500` at 71b654f.
The intermediate counter includes WITH queries. Each ledger has three
accepted notes and one synthetic image per person, with periodic edits
and paused drafts. Each operation has one traced warm-up and 25 timed
runs. p95 is the nearest-rank statistic. See [raw results](../benchmarks/scale_results.json).

## Experiment 2 · Which possible connection appears first?

Adapted common neighbours and Adamic–Adar from
[Liben-Nowell and Kleinberg](https://www.cs.cornell.edu/info/people/kleinber/link-pred.pdf)
to a graph where people connect through employers and meeting contexts.
Count gives one vote per shared context. Rarity gives each shared context
a weight of 1 divided by the natural logarithm of its distinct person count.
Graph degree reflects this ledger, so a large company can look rare.
Use `links "Maya Chen" --order rarity` to explore that alternative.

The development run used seeds 0–19. We chose count because it gave
better mean reciprocal rank than rarity on both structured scenarios.
We then ran seeds 1000–1049 with the same generator and no further tuning.

| Hidden target | Original top 5 / MRR | Count top 5 / MRR | Rarity top 5 / MRR |
| --- | ---: | ---: | ---: |
| Same team | 25.04% / .1648 | 48.13% / .2846 | 55.87% / .2686 |
| Same broad employer | 12.29% / .1071 | 19.42% / .1422 | 17.04% / .1160 |
| Random person | 5.42% / .0464 | 5.37% / .0448 | 5.42% / .0451 |

Each row uses 4,800 queries in 50 synthetic networks of 96 people. Each
person has a hidden team of six people including themselves. Four teams
share an employer. Event attendance is correlated with team membership,
with noise and an unrelated meetup and former employer. Each target was
sampled from the specified group excluding self. No direct person links
were provided. The original order follows shuffled edge insertion.
New methods break score ties by label and ID. Top five counts distinct
people. MRR averages reciprocal rank, giving zero to unreachable targets.
Queries within a network are correlated. This tests the assumed structure,
not real friendships. The random control showed no useful gain.

Run `uv run --locked python -m benchmarks.ranking`. See [paired results](../benchmarks/ranking_results.json).
The next useful evaluation would collect independently confirmed connections
with consent, hide the direct ties and split by time. Measure mistaken
identity links, top-five recall, unanswered questions, review time and how
often users correct evidence. Compare provider or model changes separately
on the same audio and extraction cases, with manual review cost included.
