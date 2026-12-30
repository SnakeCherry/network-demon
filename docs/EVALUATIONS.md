# Model evaluations and benchmarks

Run commands from the repository root. Historical results refer to the revisions listed below.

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

## Batch 4 evaluation

See [Batch 4 findings](FEEDBACK.md) and [checked results](../benchmarks/batch4_results.json).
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
