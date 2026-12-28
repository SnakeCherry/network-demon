# Network-Demon

A local CLI for reviewing networking notes. Python 3.11+ and SQLite are sufficient
for capture and search. Interpretation uses a local llama.cpp server.

## Try it

Run from the repository root. Use synthetic notes while evaluating a model.

```sh
python3 -m unittest
printf '%s\n' 'Jon Lee joined Barclays from HSBC. Research him but do not reach out.' |
  python3 -m network_demon note --offline
python3 -m network_demon notes
```

Start your trusted llama.cpp build in a separate terminal. Replace the model
path with the first GGUF shard. Keep all shards together.

```sh
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 4096 -ngl 99 --reasoning off
```

Use the captured note ID below. Inspect the evidence and proposal before
accepting. Use `reject 1` to discard the proposal while keeping the source.

```sh
python3 -m network_demon interpret 1
python3 -m network_demon notes
python3 -m network_demon accept 1
python3 -m network_demon contacts
python3 -m network_demon search Jon Barclays
python3 -m network_demon tasks
```

For later encounters, supply an existing ID with `note --contact 1`. Without
an ID, accepting a named proposal creates a separate contact. An opt-out
affects only the chosen record after acceptance. It cancels pending drafts.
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
python3 -m network_demon note --audio meeting.m4a --offline
python3 -m network_demon notes
python3 -m network_demon interpret 1
python3 -m network_demon queue
python3 -m network_demon accept 1
python3 -m network_demon profile 1
python3 -m network_demon brief 1
python3 -m network_demon introductions
python3 -m network_demon reconnect --days 90
python3 -m network_demon due
python3 -m network_demon done 1
```

Use the actual note ID for interpret and accept, the contact ID for profile
and brief, and the task ID for done. Omit --offline to interpret immediately.
Check the transcript and questions before accepting. For matching names on
action requests or cancellations, reject and recapture with --contact ID.
Save-only notes still permit distinct people with the same name.

The review shows zero-based, end-exclusive character offsets into the note
and quotes for future jobs and introduction offers. Verify attribution.
Briefs show the most recent mention per field and a local draft preview.
Reconnect uses the latest accepted note as a proxy for the last conversation.
Introduction candidates are exact name matches only. No contacts are merged.
Reminder dates use the local capture day. Supported phrases are tomorrow and
next weekday (the next occurrence, including seven days ahead on the same
weekday). Check the proposed ISO date. Other dates require clarification.
An accepted stop blocks drafts for that contact indefinitely.
DESIGN.md describes the broader plan.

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
use `python3 -m benchmarks.smoke /path/to/llama-completion /path/to/model.gguf`.
This uses a flattened prompt and a separate runtime path from server inference.

To keep completed legacy results and start a fresh structured comparison, run
`caffeinate -i bash benchmarks/mac.sh --structured-only`. Each model starts at
case one in a new run directory. Incomplete responses count as misses for
every expected field. Inspect rejected rows in structured.jsonl.

## Inspect a structured run

```sh
python3 -m benchmarks.report runs/20261228-024934
python3 -m benchmarks.report runs/20261228-024934 --policy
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
