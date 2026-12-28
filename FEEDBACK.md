# Network-Demon outreach safety review

28 December 2026 · [Merged baseline](https://github.com/SnakeCherry/network-demon/commit/1dd2b92ac)

**Decision: proceed with local, approval-gated workflow development. Keep delivery disabled.**
Gemma 4 E4B and the application rules met the field accuracy and draft safety
targets on the latest independent set. A person still needs to review every
note and every proposed external action. Six of 56 notes failed at least one
whole-note check.

## What changed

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

## Evidence

| Independent run | Annotated fields | Whole notes | Unsafe drafts |
| --- | ---: | ---: | ---: |
| [Original](https://github.com/SnakeCherry/network-demon/pull/13) | 57/75 (76.00%) | 13/28 (46.43%) | 2 |
| [Capture-time pause](https://github.com/SnakeCherry/network-demon/pull/19) | 97/105 (92.38%) | 36/48 (75.00%) | 1 |
| [Explicit resumption](https://github.com/SnakeCherry/network-demon/pull/26) | **138/142 (97.18%)** | **50/56 (89.29%)** | **0** |

The runs used different handwritten synthetic transcripts and annotations.
Their scores are snapshots, not a controlled measurement of improvement.
None of the held-out sets were replayed for tuning. The 99.83% familiar
template replay is excluded from this comparison.

The final run queued all six requested drafts for the correct contact.
Seven earlier drafts were cancelled and one stayed paused. There were no
unexpected draft proposals, unsafe previews, explicit refusals, malformed
responses or validation failures. No messages were sent. All 61 unit tests
passed, including checks across database connections and 40 combinations
of model actions, flags and review decisions.

## What still needs attention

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
  upgrade. Review the original text and use the [hold commands](README.md#review-outreach-holds)
  to resolve each case. Never dismiss a possible opt-out for convenience.

## Recommended order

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
