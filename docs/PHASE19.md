# Phase 19 · Memories across WhatsApp conversations

Use **WhatsApp · multiple ZIPs for review** on Mac for dated activity summaries. The optional Gemma checkbox also checks short conversations around candidate events. Open **Review** to link unresolved chats, then review the suggested facts. Accepted memories become available to offline search on the next profile refresh.

Try “How has my relationship with Jo changed?” followed by “What did we do together?”, “What did we plan?”, “What keeps coming up?”, “What did we both mention?” or “How often do we talk?”

## How evidence is interpreted

* Both speakers provide context. Only the contact's own statements establish their interests. An explicit ending or restart supersedes the earlier preference within the export, with line order breaking ties.
* A topic mentioned on two different days is suggested for review. A topic both people mentioned on the same day is recorded as a mutual mention. Neither establishes a preference.
* An invitation can provide context for a later acknowledgement within seven days. Cancellation clears that context. Shared plans, experiences and reported relationship changes require review. A plan never counts as attendance.
* The latest attached export supplies incoming and two-way messaging days and the largest interval of at least 30 days between incoming messages. Missing messages, travel or another channel could explain a gap. No friendship strength is inferred.
* Dates refer to supporting messages. The phone receives approved summaries only. A reviewed recurring topic can show the number and range of days it appeared. The Mac keeps source references for checking.

## Research and evaluation

[SHARE](https://aclanthology.org/2025.acl-long.704/) motivated distinguishing personal information from shared memories. [LoCoMo](https://aclanthology.org/2024.acl-long.747/) and [TReMu](https://aclanthology.org/2025.findings-acl.972/) informed cross-session aggregation and separating evidence dates from event dates. [ProgMem](https://aclanthology.org/2026.findings-aacl.120/) informed revising preferences as new statements arrive.

The research subagent wrote 48 fictional chats with 29 target observations. A correct extraction required the right kind, value, date, supporting line and review state. The tests score experiences, relationship changes, preferences and recurring topics. Separate checks cover plans and mutual mentions.

| Stage | Exact chats | Correct | Extra | Missed |
|---|---:|---:|---:|---:|
| Phase 18 | 27/48 | 10 | 7 | 19 |
| Initial whole-chat rules | 39/48 | 22 | 3 | 7 |
| After regression fixes | 48/48 | 29 | 0 | 0 |

The initial failures included dreams, wrong-chat corrections and changed preferences. All 48 cases became development tests. A separate ten-case Gemma check initially confused solo activity with joint participation twice. Requiring explicit joint language improved it from 8/10 to 10/10 on those same examples. Neither final score estimates accuracy on unseen conversations.

The rules scan the full supported timestamped text of each export. The optional local model sees at most seven nearby turns per candidate and can contribute up to two episode suggestions per chat. It skips ambiguous or sensitive-looking windows. The vocabulary is limited, indirect language can be missed and repeated events of the same type and value may collapse into one claim. The next evaluation should use independently labelled, unseen conversations and measure false attribution and review effort.

## Reproduce locally

Run from mvp. The episode benchmark requires installed Gemma weights and llama-server.

```sh
uv run --locked python -m benchmarks.phase19
uv run --locked python -m benchmarks.episodes19
uv run --locked python -m unittest
node benchmarks/memory19.mjs
node benchmarks/memory17.mjs
node benchmarks/phone9.cjs
node benchmarks/review11.cjs
node benchmarks/workspace15.cjs
```
