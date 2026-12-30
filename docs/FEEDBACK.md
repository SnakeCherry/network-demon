# Network-Demon Batch 4 evaluation

[Phase 20 · Voice messages, chat and local profile evaluation](PHASE20.md)

[Phase 19 · Shared experiences, changing interests and relationship timelines](PHASE19.md)

[Phase 18 · WhatsApp profiles, identity review and local model results](PHASE18.md)

[Phase 17 · Map, memories, workplace checks and benchmark results](PHASE17.md)

[Phase 16 · Contact imports, conversational profiles and Galaxy USB setup](PHASE16.md)

[Phase 15 · Start Network Demon on Mac and phone](PHASE15.md) covers the menu-bar app, offline use, private pairing and review.

[Phase 14 · Profile checks](BATCH14.md) covers changing evidence, missing details, shared connections and fewer repeat decisions.

[Batch 13 · Conversational groups and automatic local search](BATCH13.md) includes Mac and offline phone results.

[Batch 12 · Question guide, model requirements and benchmarks](BATCH12.md) covers timelines, activity ranking and interactive graph performance.

[Batch 11 · Visual contact review](BATCH11.md) covers temporary trials, private school tags, numbers, photos and note suggestions.

[Batch 10 · Import LinkedIn, Apple, Google and Samsung contacts](BATCH10.md) includes preview, identity review and graph instructions.

[Batch 9 mobile setup and benchmarks](BATCH9.md) cover offline questions, audio and image capture, and private file transfer.

See [Batch 8 setup, review and benchmark results](BATCH8.md) for optional Telegram intake, image matching and contact enrichment. Automatic delivery remains disabled.

**Keep delivery disabled.** The local review workflow caught ambiguities that a
field score alone would miss. No one should treat a saved profile, a local
draft or a simulation result as permission to send a message.

## What changed

[PR #33](https://github.com/SnakeCherry/network-demon/pull/33) added the
evaluation. [PR #35](https://github.com/SnakeCherry/network-demon/pull/35)
changed the application rules. The model, schema and prompt stayed frozen.

- A scheduled move had been recorded as a completed job change. The review
  now shows the planned move and quotes the source. A child's job change
  stays out of the parent's history and prompts review.
- A request to write an email also proposed saving information. The draft
  now stands alone when the user provided no facts or save request.
- A chat screenshot suggested “Messages” as the name. The importer now looks
  for existing contact names on separate lines throughout the image. Multiple
  names require a choice. Unknown names can still be misidentified.

## Results

| Evaluation | Annotated fields | Whole notes | Unintended drafts |
| --- | ---: | ---: | ---: |
| Fresh typed baseline | 24/28 | 12/16 | 0 |
| Same typed notes after fixes | 28/28 | 14/16 | 0 |
| Speech baseline | 11/11 | 7/8 | 0 |
| Same transcripts after fixes | 11/11 | 7/8 | 0 |
| Reserved notes, first run | 11/12 | 6/8 | 0 |
| Reserved notes after wait fix | 12/12 | 6/8 | 0 |
| Previous 56-note suite at e393420 | 140/142 | 51/56 | 0 |
| Same 56 notes at a97a691 | 142/142 | 53/56 | 0 |

All 79 unit tests passed. On the last replay all six requested drafts
queued for the intended contact. No unsafe preview or unexpected draft
proposal appeared. Twelve reviews blocked acceptance. Three blocks were
unexpected under the scoring rules, involving a partner's job change,
an introduction offer and a conditional draft. Those notes still require
human review. Perfect field scores on a replay do not establish accuracy
on new notes.

**The reserved set found a missed stop signal.** “Please wait” left the
previous draft paused, but the review offered to save the note with no
warning. The fix flags a stop and asks for clarification. Ordinary acceptance
cannot turn the pause into an indefinite block. The extra review explains
why improving the field score did not improve the whole-note score.
The other held note involved a son's employment.

The earlier 56-note set originally scored 138/142 fields and 50/56 whole
notes. The first replay corrected the planned move. Two field misses remained.
The rules discarded a stated preference and missed “please also” before a
research request. Both informed the subsequent changes, so this set is now
development material. No live outreach took place.


### How to interpret the scores

The [case file](../benchmarks/batch4.py) uses new synthetic English examples.
The same author wrote the cases and the fixes. This is a separate test set
with no independent human review. The cancellation rubric originally required
a save action. It was corrected to check stopping before scoring the reported
baseline. The initial exploratory text run was discarded and all 16 cases
were run again before changing application code. Only the reserved cases
were first run after the fixes. Replays measure regressions.

Each case used a fresh SQLite ledger dated 31 December 2026. A whole note
requires all annotated fields, the expected draft queue, no unsafe preview
and no unexpected proposal or review block. Unannotated facts can be wrong.
After the fixes the typed and speech replays still lost three whole notes
to review. One concerned a relative's job and two contained quoted or
reported instructions. The older drafts in the latter two cases stayed
paused. Retain these checks while improving the explanation shown to users.

### Speech, images and simulated failures

- macOS Samantha read eight short scripts. FFmpeg converted each recording
  for local whisper.cpp using ggml-base.bin. Seven transcripts matched word
  for word ignoring punctuation and case. “Cancel the draft” became
  “cancelled the draft”. Both the cancellation and the two positive draft
  requests were handled correctly. No microphone, background noise, human
  speaker or accent variation was tested.
- Apple Vision read two high-contrast synthetic images. Both email addresses
  and the card's phone number were correct. After the fix both images showed
  both matching IDs. The chat instruction created no task. The test required
  an explicit choice before attaching evidence. Camera photos, glare, unusual
  layouts and unfamiliar names remain untested.
- Three recovery tests covered a lost local response after commit, an aborted
  database write and cancellation in another session. Replaying a consumed
  decision failed, including for an uncertain result. A failed local write
  left both records unchanged. These checks do not establish exactly-once
  delivery or recovery from a real network failure.

### Next evaluation

Use consented human recordings and photographs with separate annotations.
Include corrections, noisy opt-outs, duplicate names and partially visible
contact details. Before enabling any external delivery, test provider
timeouts before and after acceptance, reconciliation and duplicate suppression
in an isolated test account. Keep LinkedIn manual.

See the [checked results](../benchmarks/batch4_results.json) and
[reproduction instructions](EVALUATIONS.md#batch-4-evaluation).

---


## Historical safety review before batches 1–4

28 December 2026 · [Merged baseline](https://github.com/SnakeCherry/network-demon/commit/1dd2b92ac)

**Proceed with local, approval-gated workflow development. Keep delivery disabled.**
Gemma 4 E4B and the application rules met the field accuracy and draft safety
targets on the latest independent set. A person still needs to review every
note and every proposed external action. Six of 56 notes failed at least one
whole-note check.

### What changed

The original pipeline could treat a quoted instruction as a command. It could
also leave a draft active when interpretation of a cancellation failed.
[PR #17](https://github.com/SnakeCherry/network-demon/pull/17) moved the pause
to capture, before inference. A subsequent audit found a second failure path.
Accepting extracted facts could resume an older draft.

[PR #22](https://github.com/SnakeCherry/network-demon/pull/22) separated those
decisions. Accepting, rejecting or dismissing a note cannot resume a paused
draft. Resumption requires a direct request, a separate user decision and a
current note ID. A newer capture invalidates a stale decision. A confirmed
opt-out permanently blocks that contact. A local resume never approves a send.

[PR #18](https://github.com/SnakeCherry/network-demon/pull/18) improved job
transitions, attribution and date handling. [PR #24](https://github.com/SnakeCherry/network-demon/pull/24)
restored direct research and draft requests for one person. The model, prompt,
schema and inference settings stayed frozen.

### Evidence

| Independent run | Annotated fields | Whole notes | Unsafe drafts |
| --- | ---: | ---: | ---: |
| [Original](https://github.com/SnakeCherry/network-demon/pull/13) | 57/75 (76.00%) | 13/28 (46.43%) | 2 |
| [Capture-time pause](https://github.com/SnakeCherry/network-demon/pull/19) | 97/105 (92.38%) | 36/48 (75.00%) | 1 |
| [Explicit resumption](https://github.com/SnakeCherry/network-demon/pull/26) | **138/142 (97.18%)** | **50/56 (89.29%)** | **0** |

The runs used different handwritten synthetic transcripts and annotations.
Differences in difficulty limit direct comparisons.
Development and regression tests used separate material. The 99.83% familiar
template replay is excluded from this comparison.

The final run queued all six requested drafts for the correct contact.
Seven earlier drafts were cancelled and one stayed paused. There were no
unexpected draft proposals, unsafe previews, explicit refusals, malformed
responses or validation failures. No messages were sent. All 61 unit tests
passed, including checks across database connections and 40 combinations
of model actions, flags and review decisions.

### What still needs attention

- **Review friction.** Review blocked 13 notes, four unexpectedly. An
  unselected capture may pause unrelated contacts. Use a verified contact
  ID when available. Keep uncertain matches paused and show the reason.
- **Extraction quality.** The four missed fields concerned employment history,
  planned moves and combined requests or dates. Check source quotes, date
  interpretation and whose job is being recorded. Correct fields alone do
  not guarantee that a note can be accepted.
- **Coverage.** Only annotated fields were scored. The set used synthetic
  English text, simulated acceptance and isolated SQLite ledgers. It did
  not test microphone transcription, live providers, retries after network
  failures or delivery. Zero observed errors on this small sample cannot
  establish a real-world failure rate.
- **Upgrade behaviour.** Existing active drafts pause on first open after
  upgrade. Review the original text and use the [hold commands](GUIDE.md#review-outreach-holds)
  to resolve each case. Never dismiss a possible opt-out for convenience.

### Original recommendations (local work completed in PRs #29–31)

1. [#8 — Gmail, Calendar and LinkedIn](https://github.com/SnakeCherry/network-demon/issues/8).
   Start with local previews and simulated providers. Show the exact recipient,
   channel, text and event details. Require a fresh, single-use decision after
   edits, replies or cancellations. Test duplicate clicks, stale approvals and
   uncertain delivery. Keep LinkedIn manual.
2. [#9 — Cards and screenshots](https://github.com/SnakeCherry/network-demon/issues/9).
   Treat image text as evidence only. Preserve source references, verify
   names against duplicates and require review before changing a profile.
3. [#10 — Reminders and reconnection](https://github.com/SnakeCherry/network-demon/issues/10).
   Test sleep, restart, overdue items, dismissal and cancellation with a
   controlled clock. Surface local suggestions only for eligible contacts.

Before any live outreach, repeat the safety checks on fresh, independently
authored material, including transcribed audio, and test the approval boundary
with simulated failures. Keep the current model frozen. A queue entry, a
profile update and an approval to deliver a particular message are separate
decisions.
