# The Networker · Progress and next steps

[Phase 26 · Conversation highlights](PHASE26.md) and [Phase 25 · Import progress and resume](firefox-export.md)
[Phase 20 · Voice messages, chat and local profile evaluation](PHASE20.md)

[Phase 19 · Shared experiences, changing interests and relationship timelines](PHASE19.md)

[Phase 18 · WhatsApp profiles, identity review and local model results](PHASE18.md)

[Phase 17 · Map, memories, workplace checks and benchmark results](PHASE17.md)

[Phase 16 · Contact imports, conversational profiles and Galaxy USB setup](PHASE16.md)

[Phase 15 · Start The Networker on Mac and phone](PHASE15.md) covers the menu-bar app, offline use, private pairing and review.

[Phase 14 · Profile checks](BATCH14.md) covers changing evidence, missing details, shared connections and fewer repeat decisions.

[Batch 13 · Conversational groups and automatic local search](BATCH13.md) includes Mac and offline phone results.

[Batch 12 · Question guide, model requirements and benchmarks](BATCH12.md) covers timelines, activity ranking and interactive graph performance.

[Batch 11 · Visual contact review](BATCH11.md) covers temporary trials, private school tags, numbers, photos and note suggestions.

[Batch 10 · Import LinkedIn, Apple, Google and Samsung contacts](BATCH10.md) includes preview, identity review and graph instructions.

**Through Batch 9** · [Code reviewed at d00e92b](https://github.com/SnakeCherry/the-networker/tree/d00e92b) · Local prototype ready for a supervised phone trial

## Decision

Prioritise one complete journey in Batch 10. Record a conversation on a phone while the Mac is asleep, review the resulting facts on the Mac later, then retrieve the corrected profile on the phone. Measure where this breaks before investing in additional integrations. No dedicated home server is required for this trial.

The core product helps you remember **who people are, how you know them, what they care about, what they specialise in and who connects them**. Its value depends on getting evidence onto the right profile, preserving changes over time and finding the right person when a question comes up.

## What works today

| Stage | Delivered | Remaining friction |
|---|---|---|
| Capture | The phone saves text, voice and images offline. The Mac accepts local files and optional inbound Telegram messages. | Phone captures require manual file transfer. A note and photo saved separately on the phone have no shared encounter ID. |
| Understand | Local speech, vision and text models can run sequentially. Image text stays separate from commands. | The Mac must be awake for inference. Real voices, crowded rooms and unfamiliar cards need more coverage. |
| Identify | Existing-contact suggestions, explicit duplicate merges, corrections and reviewable claims with sources. | Namesakes still require judgment. A confirmed merge permanently moves history. |
| Remember | Profiles accumulate interests, discussion topics, expertise, roles, affiliations and offers of help. Changes retain evidence. | Approved facts can become outdated. The phone only knows what was in its last export. |
| Connect | The Mac explores direct connections, shared organisations, time overlap, indirect routes and introduction possibilities. | Shared employment is a lead. It cannot prove acquaintance. The phone supports direct and shared-organisation questions only. |
| Retrieve | Offline English questions, profile browsing and single-person follow-ups. The Mac adds semantic expertise search and a graph view. | Mobile wording is rule-based. Ambiguity clears the current subject. |
| Act | Local draft previews, reminders, outreach holds and explicit reviews. | Automatic delivery remains disabled. Gmail and Apple Calendar remain deferred. |

**Example.** After meeting someone, record “Jo Hall used to work at Elm, specialises in energy storage and likes pottery.” Review the employer, expertise and interest against the correct Jo. Once the approved copy reaches the phone, ask “What does Jo Hall specialise in?” followed by “What do they like?” If another person also worked at Elm, inspect the dates and sources before assuming they know Jo.

## What changed by batch

| Work | Outcome |
|---|---|
| [Foundation and Batches 1–4](FEEDBACK.md) | Built the contact ledger and local review workflow, added image evidence and reminders, tested unintended drafts and fixed errors found in independent notes. |
| [Batches 5–6](GUIDE.md#build-a-profile-over-time) | Shifted the focus to evolving profiles, identity resolution, corrections, conversation and evidence-backed graph exploration. |
| [Batch 7](BATCH7.md) | Added time-aware affiliation ranking, introduction paths, related expertise search and staged local processing. |
| [Batch 8](BATCH8.md) | Added replay-safe Telegram intake, linked media, field-level enrichment and optional public identity lookup. |
| [Batch 9](BATCH9.md) | Added an installable mobile web app, local outbox, offline profile copy and repeat-safe imports. |

## Evidence and limits

| Evaluation | Baseline → result | Interpretation |
|---|---|---|
| Batch 4 whole typed notes | 12/16 → 14/16 | On reserved notes, only 6/8 whole notes passed despite 12/12 scored fields. Keep human review. |
| Batch 7 overlapping affiliation ranked first | 9/60 → 60/60 | Synthetic cases included new education coverage as well as ranking changes. |
| Batch 7 introduction decisions | 5/12 → 12/12 | Includes cases where no introduction should be suggested. |
| Batch 7 expertise retrieval | 8/19 → 17/19 | Two misses remained on replay. Only the first suggestion was scored. |
| Batch 8 card matching | 3 → 7 correct, 4 → 0 wrong | Nine of 16 fictional OCR cases correctly deferred. This isolates matching from camera and OCR quality. |
| Batch 9 conversational retrieval | 7/13 → 13/13 answerable turns | Both versions deferred seven additional ambiguous or unsupported turns. The test checked IDs and field types. |
| Batch 9 offline handoff | 3 captures imported, 0 duplicates on replay | A mobile-sized Brave browser used a simulated microphone. It retained all three items through reload and profile replacement. |

The report check reran **138 Python tests**, the 16-case card benchmark and the 20-turn conversation benchmark. All tests passed and both benchmarks reproduced the published results. The other rows summarise earlier runs. Later development fixtures were visible to implementers. These results establish regression coverage, not expected accuracy on a personal network.

Both [mobile exchange](https://github.com/SnakeCherry/the-networker/pull/68) and [phone interface](https://github.com/SnakeCherry/the-networker/pull/69) were merged. The GitHub issue and PR queues were empty when this review began. The following roadmap is proposed work.

## Deferred phone roadmap (originally proposed for Batch 10) · Make the phone-to-Mac journey dependable

| Order | Work | Proposed acceptance test |
|---|---|---|
| 1 | Install on a physical phone over a trusted HTTPS origin. Start with fictional contacts. | In airplane mode, reopen after a phone restart, answer a follow-up, record audio and save a photo. Confirm all items remain after an app restart. |
| 2 | Measure the manual route before automating. Log taps, time to save, time to review and correction effort. | Complete 10 encounters including namesakes, a changed employer and a noisy recording. Record every failure and manual recovery. |
| 3 | Group voice, text and images by encounter. Keep a unique ID for each item. Show pending, received, needs review and failed states. | Deliver the photo first, interrupt transfer and retry. Restore the correct grouping without creating duplicate notes or attaching an image to the wrong person. |
| 4 | Test a private transfer folder with the existing sync setup. Verify that the phone can actually exchange files with the installed app. Keep explicit export as a fallback. | Replay 100 unique captures with duplicate deliveries, interrupted transfers and a Mac restart. Require 100 intact captures, no duplicate effects and no receipt before durable import. |
| 5 | Return versioned approved profiles and import receipts. Display freshness and prevent accidental rollback. | Correct a job, withdraw an interest and merge a duplicate. The next phone refresh must reflect all three, reject an older copy and retain unsent captures. |

**Architecture boundary.** Keep the live SQLite database on the Mac. Exchange immutable capture files, receipts and approved snapshots. Test whether background transfer is practical on the target phone before promising unattended sync. If the browser requires a manual share action, measure that workflow before deciding whether a native companion is justified.

**Privacy boundary.** The current JSON files contain plaintext personal information. Keep them outside served directories and source control. Browser storage can be evicted. Retain a private backup until import is confirmed. A sleeping Mac delays processing. No live Telegram credentials, phone installation, vault connection or sync configuration were verified during this report.

## After Batch 10

1. **Batch 11 · Validate relationship quality independently.** Freeze a fresh evaluation set before changing the rules. Include accents, noisy audio, similar names, former roles, changing preferences and unrelated companies with similar names. Score whole encounters, incorrect identity assignments, missed facts, unsupported connections and review time. Treat a wrong-person attachment as a release blocker.
2. **Batch 12 · Improve the questions that fail most often.** Prioritise natural phrasing, time-aware mobile paths and explanations showing why someone might help. Keep reported relationships distinct from inferred links. Test retrieval speed on a larger fictional network.
3. **Later · Add optional integrations.** Consider a read-only Obsidian projection once updates and withdrawals propagate reliably. Revisit Gmail drafts and Apple Calendar only after the core workflow is dependable. Preserve explicit approval for external actions.

**Success criterion for the next release:** a user can capture a meeting away from the Mac, recover from an interrupted transfer, approve the right facts once and retrieve the corrected answer offline without losing the original evidence.
