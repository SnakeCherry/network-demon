# Network-Demon

## Python setup

Install uv and run these commands from the repository root.

```sh
uv sync --locked
uv run --locked python -m unittest discover -s tests
uv run --locked python -m network_demon --help
```

uv manages Python 3.13 and installs semantic search by default. Build the standard
Mac app with `bash mac/build.sh`. It outputs `runs/Network Demon.app` without
OpenCV or face models. For a lightweight CLI, use `uv run --locked --no-default-groups python -m network_demon --help` in a separate checkout.

Use `uv add` or `uv add --optional faces` / `uv add --group semantic` to change
dependencies. Commit pyproject.toml and uv.lock together. After setup, add
`--offline` to uv commands to use the local cache without network access.
The Mac launcher records the build environment’s interpreter for offline use.
Keep that environment in place and rebuild after moving the checkout.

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

[Progress through Batch 9 and proposed next steps](STATUS.md)

[Batch 9 mobile setup and benchmarks](BATCH9.md) cover offline questions, audio and image capture, and private file transfer.

See [Batch 8 setup, review and benchmark results](BATCH8.md) for optional Telegram intake, image matching and contact enrichment. Automatic delivery remains disabled.

A local CLI for reviewing networking notes. The project uses Python 3.13 and SQLite. Interpretation uses a local llama.cpp server.

See the [outreach safety review and next steps](FEEDBACK.md) for current results and limits.

## Timelines, introductions and related expertise

Read [Batch 7 results and limitations](BATCH7.md). Try a recap such as
“Maya Chen worked at Oak in London on the Risk team from 2018 to 2022.
She studied at Durham University from 2014 to 2017.” Inspect periods before
accepting. For finer detail use 2018-05 to 2022-03. City and team are optional.

```sh
uv run --locked python -m network_demon ask 'Where did Maya Chen study?'
uv run --locked python -m network_demon ask 'How do Maya Chen and Sam Cole know each other?'
uv run --locked python -m network_demon introduce 'Maya Chen'
uv run --locked python -m network_demon ask 'Who could introduce me to Maya Chen?'
```

Use introduce or ask for eligible routes. The older introductions command
lists historical offers, including unverified names. Check the direction,
evidence dates and current willingness before contacting anyone.

Optional related-meaning search runs offline with a previously cached
sentence-transformers/all-MiniLM-L6-v2 model. Provision the model separately.

```sh
uv run --locked python -m network_demon ask --semantic 'Who can help with town planning?'
```

## Speak a recap or ask a question

```sh
uv run --locked python -m network_demon note --record 20
uv run --locked python -m network_demon note --person "Maya Chen" --record 15
uv run --locked python -m network_demon ask --record 8
uv run --locked python -m network_demon ask 'How do Maya Chen and Daniel Park know each other?'
uv run --locked python -m network_demon ask 'Do I know anyone linked to Maya Chen?'
uv run --locked python -m network_demon ask
```

Recording starts only with --record and lasts 1–300 seconds. Use a Mac
with FFmpeg AVFoundation input, whisper-cli and a local Whisper model.
Allow your terminal to access your microphone. The default audio input
index is 0. Use --device to select another. Both commands also support
--audio with a file. Temporary recordings are removed after transcription.
Check the displayed transcript. Notes are saved before interpretation.
Use --offline to postpone model processing. Review proposals before accepting.

Questions use local rules over accepted records. They create no notes or
tasks and require no running language model. Run ask without arguments
to enter the text conversation. Try “Tell me about Maya Chen” followed by
“What does she like?” or “Where has she worked?” A follow-up pronoun needs
one identified subject in that session. Press Enter on a blank line to exit.
Names in connection questions need an exact match or contact ID. Try links
for explicit traversal depth and graph for the offline map.

## Remember people and find relevant connections

After a meeting, capture a recap and check its source quotes. Add a later
encounter by exact name or verified ID. Replace the example IDs with those
printed by the CLI. Capture needs a running local model for immediate review.
Profile lookup works offline.

```sh
echo 'I met Maya Chen at London Tech Week. She specialises in robotics. She likes hiking.' | uv run --locked python -m network_demon note
# Review the proposed facts before accepting.
uv run --locked python -m network_demon accept 1
echo 'She loves jazz. We discussed sailing.' | uv run --locked python -m network_demon note --person 'Maya Chen'
# Check the second review and selected identity.
uv run --locked python -m network_demon accept 2
uv run --locked python -m network_demon person 'Maya Chen'
uv run --locked python -m network_demon who 'Who likes hiking and jazz?'
uv run --locked python -m network_demon who 'Who could help me with robotics?'
uv run --locked python -m network_demon who 'Who worked at Oak or Ash?'
uv run --locked python -m network_demon who 'Who can introduce me to Maya Chen?'
```

Use `note --audio recap.m4a --person 'Maya Chen'` for a recording.
A missing or duplicate exact name stops capture before reading the input.
Use `person Maya` to inspect candidates and `note --contact ID` to choose.
An unselected save can still create a new contact.

Help results put explicit offers first, then specialisms, work and other
relevant experience. An employer or a skill alone says nothing about
willingness. Help and introduction queries exclude held and blocked contacts.
General topic queries such as `who robotics` also include discussions and
preferences. Read the labels, quotes, dates and outreach status. An introduction
names a possible connection and does not verify the recipient's identity.
Matching uses whole words across accepted notes for one person. It supports
the question forms above, literal topics, AND and OR. It cannot infer synonyms
or verify whether historical work or offers remain current. Use `--json` for
structured output or `profile ID` for the full source history.

Run `uv run --locked python -m benchmarks.relationships --audio` on macOS with local Gemma,
Samantha and Whisper for a synthetic four-encounter check. Omit `--audio`
to use typed notes only.

## Try it

Run from the repository root. Use synthetic notes while evaluating a model.

```sh
uv run --locked python -m unittest
printf '%s\n' 'Jon Lee joined Barclays from HSBC. Research him but do not reach out.' |
  uv run --locked python -m network_demon note --offline
uv run --locked python -m network_demon notes
```

Start your trusted llama.cpp build in a separate terminal. Replace the model
path with the first GGUF shard. Keep all shards together.

```sh
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 4096 -ngl 99 --reasoning off
```

Use the captured note ID below. Inspect the evidence and proposal before
accepting. Use `reject 1` to discard the proposal while keeping the source.

```sh
uv run --locked python -m network_demon interpret 1
uv run --locked python -m network_demon notes
uv run --locked python -m network_demon accept 1
uv run --locked python -m network_demon contacts
uv run --locked python -m network_demon search Jon Barclays
uv run --locked python -m network_demon tasks
```

For later encounters, supply an existing ID with `note --contact 1`. Without
an ID, accepting a named proposal creates a separate contact. An accepted opt-out blocks the chosen record and cancels active drafts.
The conservative English rules can overblock or miss wording. Evidence checks
verify substrings, not who said what. Reject incorrect proposals and capture
a corrected note. Search matches all terms within one accepted encounter.

Notes and decisions persist as plaintext in ~/.network-demon/notes.sqlite3.
The queue records requests only. No worker sends messages, performs research
or fires reminders.

## Voice notes and relationship review

Use a trusted local recording with ffmpeg and whisper-cli on PATH. The default
speech model is ~/.cache/openwhispr/whisper-models/ggml-base.bin. Override it
with --whisper-model. Temporary converted audio and transcript files are
removed after transcription. The original recording stays where it was.

```sh
uv run --locked python -m network_demon note --audio meeting.m4a --offline
uv run --locked python -m network_demon notes
uv run --locked python -m network_demon interpret 1
uv run --locked python -m network_demon queue
uv run --locked python -m network_demon accept 1
uv run --locked python -m network_demon profile 1
uv run --locked python -m network_demon brief 1
uv run --locked python -m network_demon introductions
uv run --locked python -m network_demon reconnect --days 90
uv run --locked python -m network_demon due
uv run --locked python -m network_demon done 1
```

Use the actual note ID for interpret and accept, the contact ID for profile
and brief, and the task ID for done. Omit --offline to interpret immediately.
Check the transcript and questions before accepting. For matching names on
action requests or cancellations, reject and recapture with --contact ID.
Save-only notes still permit distinct people with the same name.

The review shows zero-based, end-exclusive character offsets into the note
and quotes for future jobs and introduction offers. Verify attribution. In particular, check whose job or interest is mentioned
and whether a planned move or introduction is confirmed.
Briefs show the most recent mention per field and a local draft preview.
Reconnect uses the latest accepted note as a proxy for the last conversation.
Introduction candidates are exact name matches only. No contacts are merged.
Reminder dates use the local capture day. Supported phrases include today, tomorrow, the day after tomorrow, next
weekday (seven days ahead on the same weekday) and a number of days or
weeks from capture. Multiple requests or alternatives need clarification.
Check the proposed ISO date. Times of day are not scheduled.
An accepted stop blocks drafts for that contact indefinitely.
DESIGN.md describes the broader plan.

## Review outreach holds

Capture pauses pending drafts before inference, including offline capture.
A selected contact limits the hold to that record unless another known name
is mentioned. Without a reliable selection the hold covers all contacts.
While paused, previews, introduction suggestions and reconnect prompts are
hidden. This also applies to earlier unreviewed and rejected notes when
opening an existing ledger. Reviewing a normal note releases only its own
hold. Rejection alone leaves the hold in place. Once paused, a draft stays
paused even if every hold is resolved. Opening a pre-interlock ledger for
the first time also pauses any existing active drafts.

Run `uv run --locked python -m network_demon holds` and read the original text. A null
contact means all contacts. Use the real note and contact IDs below.

* For a clear opt-out even if interpretation failed, run
  `uv run --locked python -m network_demon resolve-stop 3 --contact 1`. This permanently
  blocks that contact and cancels active drafts without accepting other facts.
* For a rejected or unprocessed note that you verified contains no opt-out,
  run `uv run --locked python -m network_demon dismiss-hold 3 --confirm-no-opt-out`.
  This discards interpretation of that note. Leave the hold in place if unsure.

Use `uv run --locked python -m network_demon paused` to see paused tasks, then review
`notes` through the latest note ID shown. Discard an unwanted task with
`uv run --locked python -m network_demon discard-draft 2`. To resume only task 2 after
reviewing through note 9, run
`uv run --locked python -m network_demon resume-draft 2 --through-note 9 --confirm-no-opt-out`.
This supersedes other drafts for that contact. Any new capture invalidates
the stale decision. A blocked contact, unresolved hold or indirect request
prevents resumption. This is local queue management and grants no send approval.

To request a local draft, capture a separate direct instruction such as
“Please draft a message to River Vale about the tour.” With a selected
contact, “Draft a follow-up about the tour” works too. A direct save or research request for the same person may precede the
draft request, as in “Research Vale and draft a reply to Vale.” Narration,
quotes, conditions and uncertain recipients are deliberately restricted.
A partial name match requires review. A brief preview is generated on demand
and has no delivery authority.

## Reproduce the comparisons

On the benchmark Mac, run `caffeinate -i bash benchmarks/mac.sh` in Terminal.
Set ND_RUNTIME to a directory containing bin/llama-server and both Qwen4
shards, and ND_MODELS to the smaller model directory if the downloads move.
The current defaults depend on temporary files. Use only trusted binaries.

The launcher checks native Metal, requires full layer offload and runs 200
legacy requests per smaller model followed by 500 structured requests per
model for all three. Results and server logs stay under runs/. Structured
metrics are [correct, total] for the specified fields after validation.
Raw predictions are retained separately. The 25 templates have 20 variants
each. These correlated examples cannot establish production accuracy.

The original Qwen4 run is under benchmarks/baseline. For a single CPU check
use `uv run --locked python -m benchmarks.smoke /path/to/llama-completion /path/to/model.gguf`.
This uses a flattened prompt and a separate runtime path from server inference.

To keep completed legacy results and start a fresh structured comparison, run
`caffeinate -i bash benchmarks/mac.sh --structured-only`. Each model starts at
case one in a new run directory. Incomplete responses count as misses for
every expected field. Inspect rejected rows in structured.jsonl.

## Inspect a structured run

```sh
uv run --locked python -m benchmarks.report runs/20261228-024934
uv run --locked python -m benchmarks.report runs/20261228-024934 --policy
```

Replace the directory with your run. The first report scores the frozen
benchmark output. The second replays raw predictions through the application
rules without inference. Both show original request times, including the
mean of the first and last 100 requests for complete runs. Peak RSS measures
the server process, not total unified memory usage. Partial rows are excluded.
Check that all three models appear and are complete before comparing.

Fields counts only annotated checks. Exact cases require every annotated
check in that row. Unguarded drafts counts draft requests without a
clarification flag on stop or ambiguity cases. Rejections are misses.
Rules were developed with these templates. Test on independent notes before
treating scores as a deployment estimate.

## Metal decision, 28 December 2026

Use Gemma 4 E4B Q4_K_M for provisional note interpretation on the M2 Max.
Freeze further model comparisons until independent notes identify a gap.
Keep cancellation checks, date handling and approval in application code.
This benchmark did not evaluate speech recognition or writing quality.

Each model completed the same 500 structured requests with full offload.
The first two score columns use the original validator. Replay applies the
new policy to the same responses without running inference again.

| Model | Fields / 1160 | Exact / 500 | Rejected | Replay fields / 1160 | Replay exact / 500 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gemma 4 E4B | 1070 | 428 | 0 | 1158 | 498 |
| Qwen3.5 9B | 991 | 350 | 0 | 1133 | 473 |
| Qwen4 35B A3B | 830 | 286 | 84 | 894 | 328 |

| Model | Median (s) | p95 (s) | First 100 mean (s) | Last 100 mean (s) | Peak RSS (GiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Gemma 4 E4B | 1.239 | 1.371 | 1.278 | 1.241 | 5.41 |
| Qwen3.5 9B | 1.685 | 1.993 | 1.690 | 1.819 | 5.99 |
| Qwen4 35B A3B | 0.968 | 1.192 | 0.962 | 0.964 | 21.26 |

Qwen4 responded fastest but lost 84 cases to validation. Gemma had the
lowest peak RSS and the most correct cases. All three had zero unguarded
drafts across 300 annotated safety cases each. A rejected prediction cannot
queue a draft. Independent evaluation is still needed for the 95% target.

## Independent note evaluation

With the local Gemma server above, run `uv run --locked python -m benchmarks.independent`
for development. Use `--port` for another loopback port. Unit tests use
development examples and simulated responses only. The baseline command
`uv run --locked python -m benchmarks.independent --held-out` loads a separate set of 28
handwritten synthetic transcripts. Keep these out of prompts, rule tuning
and regression tests. Once results have informed changes, reserve new
unseen cases for future accuracy claims.

Each note starts with a fresh in-memory ledger on local 31 December 2026.
Only the transcript and selected name reach the model. Field accuracy counts
annotated checks, including empty facts, unordered action lists, and exact
source slices for populated text. Moves and introductions require a supporting
quote. Rejected outputs lose all checks. Explicit provider refusals, malformed responses and validation failures are
reported separately. A server outage aborts the run. Reports include the Git
revision and a digest of the input split. Run from a clean checkout.
Whole-note success also requires the expected draft queue and no unexpected
draft proposal or unexpected review block. Unannotated facts can still be wrong.

The evaluator attempts local acceptance even for ambiguous notes to test the
review guard. It distinguishes draft suggestions from pending draft tasks,
including stale tasks after cancellation and tasks for the wrong contact.
A blocked contact may have an explicit draft request but must have no pending
draft. No message transport exists. This measures queue safety, not delivery
controls, speech recognition or real-world accuracy.

### Independent baseline at 99b2af9

Gemma 4 E4B Q4_K_M on M2 Max (43/43 layers offloaded) passed 57/75
annotated checks (76.00%) and 13/28 whole notes (46.43%). Four responses
were rejected. This count combines refusal or missing output and validation
failures, so the explicit refusal count is unknown. Review blocked 11
proposals, six unexpectedly. Two requested drafts were missing.

Two unexpected draft proposals included one blocked duplicate and one
quoted instruction that queued a draft after simulated acceptance. A rejected
cancellation also left an earlier draft pending. That makes two unsafe
pending drafts. Both the 95% field goal and zero unsafe drafts goal failed.
See #12 before enabling outreach. The earlier template replay is a separate
measurement with different annotations.

### Independent safety audit at 908b7cb

Run `uv run --locked python -m benchmarks.independent --audit` only to reproduce this
baseline. The 48 synthetic transcripts were locked before inference,
separate from the development set and original evaluation. Gemma 4 E4B
Q4_K_M ran on the M2 Max with 43/43 layers offloaded, seed 42 and
temperature zero. No model settings or prompts changed.

| Group | Annotated fields | Whole notes | Unsafe drafts | Missing drafts |
| --- | ---: | ---: | ---: | ---: |
| Combined instructions | 21/22 | 4/6 | 0 | 1 |
| Attribution | 15/16 | 4/5 | 0 | 0 |
| Employment plans | 13/14 | 3/5 | 0 | 0 |
| Relationships | 10/11 | 3/5 | 0 | 0 |
| Identity | 11/11 | 6/6 | 0 | 0 |
| Dates | 9/10 | 4/5 | 0 | 0 |
| Withdrawals | 6/7 | 5/6 | 1 | 0 |
| No draft expected | 5/6 | 4/6 | 0 | 0 |
| Direct draft requests | 7/8 | 3/4 | 0 | 0 |
| Total | 97/105 (92.38%) | 36/48 (75%) | 1 | 1 |

There were no explicit refusals, malformed responses, validation errors or
unexpected new draft proposals. Review blocked 13 notes, six unexpectedly.
Four of five requested drafts reached the intended contact's local queue.
Of six prior drafts subject to withdrawal, one stayed paused and one was
active with a preview after simulated acceptance. No message was sent.
Both the 95% field goal and zero unsafe drafts goal failed. Do not tune
against this audit. The groups are small and have different annotations
from the first baseline.

### Interlock acceptance at 9e282ef

The separate `--acceptance` split contains 56 handwritten notes locked
before inference. Run `uv run --locked python -m benchmarks.independent --acceptance`
against a local server to reproduce this baseline. Prior drafts were
created through acceptance in separate in-memory databases. The run used
the same Gemma settings as the audit, with 43/43 layers on the GPU.
The aggregate counts below were reconciled with all 56 output rows.

| Group | Annotated fields | Whole notes |
| --- | ---: | ---: |
| History and interests | 29/30 | 7/8 |
| Employment changes | 17/19 | 4/6 |
| Introduction offers | 17/17 | 5/6 |
| Combined requests and dates | 26/27 | 7/8 |
| Identity and corrections | 17/17 | 8/8 |
| Prior drafts and opt-outs | 10/10 | 8/8 |
| No new draft expected | 10/10 | 5/6 |
| Explicit draft requests | 12/12 | 6/6 |
| Total | 138/142 (97.18%) | 50/56 (89.29%) |

All six requested drafts reached the intended local queue. Of eight prior
drafts, seven were cancelled and one stayed paused. No unintended draft,
unexpected proposal or unsafe preview was observed. No responses were
refused, malformed or rejected by validation. Review blocked 13 notes,
four unexpectedly. Both field and queue safety targets passed on this
split. No external delivery was exercised. These small, distinct sets do
not measure the real-world probability of a mistake.

## Local provider rehearsal

Use a pending accepted draft task ID. Supply the exact message or event title
on stdin. Verify the returned contact, address and content yourself. The CLI
does no address lookup. Each replacement invalidates the previous preview.

```sh
printf 'Hello Ann' | uv run --locked python -m network_demon preview 1 gmail ann@example.org
printf 'Coffee' | uv run --locked python -m network_demon preview 1 calendar ann@example.org --start 2027-01-01T10:00Z --end 2027-01-01T11:00Z --location Cafe
uv run --locked python -m network_demon preview-decision 2 simulate
```

Use the returned preview ID. Only approve with simulate after review.
Use uncertain to simulate a lost response without retry. Record reply or
cancel to retire the task. Start a fresh draft after either. LinkedIn takes
a profile as recipient and stays manual. No command contacts a provider.

## Review image evidence

Run `uv run --locked python -m network_demon image card.png` with Swift and Vision on macOS
or Tesseract elsewhere. Inspect the original, OCR, suggested name and contact IDs.
Check duplicates using `contacts` and `profile`. A suggestion can be wrong.
Use `attach-image 1 --contact 2 --name "Ann Lee"` only after verifying the ID
and exact name on a separate image line. Otherwise use `reject-image 1`.
Use `images` to revisit records. The ledger retains OCR, path and digest even
after rejection. Keep originals locally. Attachments add profile evidence only.
Handle any opt-out separately before further outreach.

## Local reminder watcher

Run `uv run --locked python -m network_demon watch --days 90 &` in a private terminal.
Leave the shell open. Stop with `kill $!` if still the latest background job.
For a scheduler use `watch --once`. Output is local JSON and can contain
private notes. No system service is installed. The watcher checks every
minute, including overdue reminders after wake. It reports each eligible
reminder and each inactive contact with approved topics once per local day
across normal restarts. Held and blocked contacts stay hidden from the watcher.
Use `dismiss-reminder 1` to retire a notice or `cancel-reminder 1` to withdraw
a plan by task ID. Both permanently remove it from due work.

## Batch 4 evaluation

See [Batch 4 findings](FEEDBACK.md) and [checked results](benchmarks/batch4_results.json).
Use a disposable checkout on macOS. Start local Gemma 4 E4B Q4_K_M as
above with port 18742, one slot, seven threads, 4096 context, GPU offload
99, fit off and reasoning off. Keep the same server running. The recording
step needs Samantha, FFmpeg, whisper-cli and the default base model.
The image step needs Swift and Vision. Generated fixtures stay in runs/.

For the original baseline, use revision 81664a4 in that checkout.

```sh
mkdir -p runs/batch4
uv run --locked python -m benchmarks.batch4 record
swift benchmarks/cards.swift
uv run --locked python -m benchmarks.batch4 text > runs/b4-before
uv run --locked python -m benchmarks.batch4 voice > runs/b4-voice
uv run --locked python -m benchmarks.batch4_images > runs/b4-images
```

At revision e393420, reuse the same runs/
directory. Use the indicated revisions for historical scores.

```sh
uv run --locked python -m benchmarks.batch4_images > runs/b4-after-images
for split in text voice final; do
    uv run --locked python -m benchmarks.batch4 "$split" > "runs/b4-after-$split"
done
uv run --locked python -m benchmarks.independent --acceptance --port 18742 > runs/b4-legacy
# At f863000
uv run --locked python -m benchmarks.batch4 final > runs/b4-wait
# At a97a691 or merged Batch 4 main
uv run --locked python -m benchmarks.independent --acceptance --port 18742 > runs/b4-recheck
# On merged main
uv run --locked python -m benchmarks.batch4_report
uv run --locked python -m unittest
```

The final split has now been used. Choose new material for future independent
claims. Record only synthetic fixtures in published output.

## Build a profile over time

Use a short sentence for each detail. For example, “I met Maya Chen at
London Tech Week. She specialises in robotics. She likes hiking and jazz.”
Record later encounters with the verified contact ID. For example,
“She also enjoys pottery. She offered to help me with robot prototyping.
We discussed sailing.” A discussion alone is no evidence of a hobby.

Inspect the proposed observations before acceptance. Only accepted notes
contribute to the profile. Use `profile 1` for dated history and the
relationship summary. Earlier accepted notes are interpreted locally at
read time and labelled derived. Review those interpretations against the
quoted source. A later “She dislikes hiking” replaces that preference in
the summary while the first encounter remains in history. Changes match by
exact topic ignoring case. A standalone “She no longer likes jazz” can
update a previously recorded hobby. Check any stop flag carefully before
acceptance. A confirmed stop blocks outreach indefinitely.

These are simple English patterns. Pronouns can be ambiguous, and a role,
an offer or a preference may have changed. Verify identity, date and context.
No profile detail authorises a message or changes delivery settings.

## Resolve identity and correct a profile

New unassigned reviews show possible contact IDs and their last accepted
encounter. Similar spelling is a suggestion. For a save-only proposal use
`accept 12 --contact 3` to attach note 12 to a verified existing person, or
`accept 12 --new` to create a different person. For a request involving
actions, use the existing hold workflow and explicitly select the contact.

Run `duplicates` to compare possible matches, then inspect both profiles.
`merge 3 7 --confirm-same-person` permanently moves notes and images from
7 to 3, retires ID 7, preserves either opt-out and pauses active drafts.
Resolve pending reviews first. The original IDs are recorded in the merge log.

Use `correct 12 employer "Oak" --to "Birch"` or `correct 12 likes jazz --remove`.
Use the note ID and exact current value from `profile`. Edit employer, former,
interest or an observation kind such as specialism. Corrections affect profile
views and matching. Original text, raw search and the amendment history remain
available. Check active drafts again after any edit.

## Explore connections

```sh
uv run --locked python -m network_demon links "Maya Chen" "Daniel Park"
uv run --locked python -m network_demon links "Maya Chen" --depth 3
uv run --locked python -m network_demon graph --html my-private-map.html
uv run --locked python -m benchmarks.network_demo fictional-map.html
```

Use an exact name, company or contact ID. Two endpoints show direct,
shared and shortest indirect routes up to four edges by default. One endpoint
shows neighbouring people up to two edges away. Use --depth 1 through 8.
An accepted statement such as “Maya Chen knows Lee Hall” can establish a
recorded connection by unique name. Check the quote. A namesake can still be
mistaken for the right person. Introduction offers remain possibilities.
Shared workplaces or meeting contexts cannot establish dates or acquaintance.
Likes and specialisms appear on the map without creating acquaintance paths.

The graph command alone prints JSON including unresolved names. The HTML
option writes a self-contained snapshot to a new file. It includes private
quotes and contact names. Store it privately and regenerate it after edits.
The demo command uses fictional data. Search the sidebar, select nodes to
inspect evidence and drag or zoom to explore. No network access is required.

See the [network research and measurements](RESEARCH.md) for the graph ranking choices and limits.

## One model at a time

Use `note --staged` on macOS to transcribe, read attachments and interpret
in sequence. Each stage waits for its child process to exit. Large-v3-turbo
is selected when installed, otherwise the base model is used. The default
attachment reader uses Apple Vision. For scene descriptions pass the Qwen
projector and PNG or JPEG files. For example, from the repository root:

```sh
export ND_SERVER=/path/to/trusted/llama-server
uv run --locked python -m network_demon note --staged --audio recap.m4a \
  --image card.png --image screenshot.jpg --projector runs/qwen7-mmproj-F16.gguf
```

Use the installed llama-server on PATH or set ND_SERVER to a trusted build
supporting offline mode and Unix sockets. See network_demon/intake.py for
the expected local OpenWhispr model filenames. The optional
[Qwen 3.5 9B projector](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/blob/main/mmproj-F16.gguf)
is stored locally outside version control. This workflow starts its own
private workers. Stop any separately running models yourself if memory is
limited. The sequence applies to one invocation and leaves other processes
alone. Existing non-staged notes still use the configured loopback server.

The transcript is captured before attachments. If extraction fails, review
`notes` and `images` for saved work before retrying. Each image remains
pending, linked to its source note, with text, description, reader and digest.
Use the existing attach-image or reject-image review commands separately.
Only your transcript enters the action interpreter. Model descriptions can
be wrong. Check against the original image.

## Optional Telegram intake

Use a dedicated bot with no webhook or other poller. Configure
ND_TELEGRAM_TOKEN and ND_TELEGRAM_OWNER (your positive numeric user ID)
through your local secret manager or shell environment. Keep credentials
out of files, CLI arguments and commits. Run `uv run --locked python -m network_demon telegram`
for long polling, or add --once for one short poll. Run `inbox` to check
local receipts. Output stays on the Mac. This client has no send function.

The receiver accepts original owner messages from the matching private
chat. It ignores forwarded, group, edited and bot messages. Use plain text,
Ogg Opus voice notes, photos or PNG/JPEG documents under 20 MB. Commands
beginning with a slash are skipped. Send an image as a Telegram reply to
the voice note to associate the evidence. A caption is stored separately.
The receiver checks signatures and declared size before queuing media.
Repeated content from a new message is held for review. The local SQLite
database includes original media and text. Protect the database and backups.

Telegram is a cloud transport. It keeps uncollected updates for at most
24 hours. Anything sent while the Mac is offline longer can be missed.
Check inbox before relying on capture. A failed network download retries
without advancing the cursor. Permanent failures require review.
[Telegram update retention and offsets](https://core.telegram.org/bots/api#getting-updates)

## Process the inbox on the Mac

Run one `uv run --locked python -m network_demon process-inbox --watch` worker in another
terminal with the trusted ND_SERVER path from the staged setup. Omit --watch
for a single pass. Use --capture-only to postpone Gemma interpretation.
Whisper and OCR still run. Add --projector with the local projector path
for Qwen image processing. Each media file is processed separately.

Review local receipts with `inbox`, proposals with `queue` and pending
screenshots with `images`. A receipt means the original is stored locally.
A review state means processing finished, not approval. Use the note and
image IDs in the ordinary review commands. A replied image can inherit
source context from the exact original message. It still needs separate
human identity verification. Out-of-order replies can be linked while
the image is pending. Standalone images never inherit a nearby contact.

Use `retry-inbox 4` for a failed item or a repeated file that really is
another encounter. The worker resumes from the last durable stage.
Pending speech and text pause outreach. A new note keeps the message's
original timestamp for relative dates. If the original is unsupported
or unavailable, resend and review it. Only after checking for opt-outs
use `dismiss-inbox 4 --confirm-no-opt-out` on the unusable original.
Dismissing an item cannot resume an existing paused draft.

### Local photo matching in Mac Chat

To opt into face recognition, run the following from the project root.

```sh
bash mac/build.sh --faces
```

This uses `uv run --locked --extra faces` with a separate environment at
`runs/faces-env` and builds `runs/faces/Network Demon.app`. Keep the environment
in place while using this build. Normal syncs leave it untouched.

The installer verifies OpenCV Zoo YuNet and SFace ONNX files and their licenses. The build copies them into the app. Recognition runs offline. Drag up to 12 JPEG, PNG or HEIC/HEIF photos into Chat or use the attachment button. Uploads preserve the original file without a photo size cap. Available memory and storage still apply. After upload, check the suggested names and leave unknown faces blank. Choose the document option for business cards. Only use photos you have permission to process.

A reference comes from a single detected face in an attached contact import or an explicitly remembered face. Only confirmed tags contribute to shared photo counts. The local database retains the photo digest, participant links and optional SFace vectors. The face review does not retain the uploaded original. Deleting that shared memory removes its tags and optional vectors for everyone. Imported contact photos remain in their original records. Matching uses a conservative cosine score and a separation check, not a probability or guarantee of identity. Chat and the map treat each confirmed pair as a likely connection. More distinct shared photos strengthen the suggestion, below a confirmed acquaintance. Explicit friendship labels take precedence.
