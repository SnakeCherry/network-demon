# Network-Demon voice notes and contact search

After meeting someone, leave a voice note with their name and what you remember. Network-Demon helps you reconnect and later find people in your existing network by their work and interests.

## In scope

- Run Network-Demon on your everyday MacBook. Receive notes and attachments through Telegram. Keep the database and task queue on the MacBook. Resume work and collect pending Telegram updates automatically once awake and connected.
- Accept a spoken recap on its own, with optional LinkedIn screenshots, profile links or business card photos.
- Transcribe the note and capture who you met, where, what you discussed and any promises.
- Find the likely LinkedIn profile and examples of their work. Ask for help with ambiguous matches.
- Use adaptive research. Accept a request to go deeper in the original voice note or a later Telegram message.
- Create or update one contact per person. The current list is small enough that its format need not drive the design.
- Automatically draft a personalised first message for every verified new contact unless you opt out. Require your explicit approval before every send, including follow-ups.
- Answer questions about past employers and combinations of interests across existing and new contacts.
- Track replies, follow-ups and meeting briefings. Stop browser work on any CAPTCHA, security challenge or restriction.

## Architecture decision

Network-Demon runs the workflow on the MacBook. The application owns the queue, contact records, identity checks, approvals, scheduling and recovery. It calls OpenClaw specialist subagents for individual tasks and validates their results before changing any records. Subagents cannot merge contacts or send outreach.

## Local processing and model costs

Keep routine note processing and subsequent changes on the MacBook wherever quality permits. Reserve frontier models for writing messages and complex judgements. The app decides which tasks to delegate before any paid model call. Keep approvals and sending under application control.

### Routing decision

Use local processing first. Escalate complex decisions and writing automatically to a frontier model through OpenClaw. A frontier call never grants permission to send. During unattended periods the Mac can use more memory for harder work. Benchmark each candidate before giving it more responsibility.

### Proposed routing

- **Application code.** Resolve replies by Telegram message ID. Apply explicit buttons, validate changes, query SQLite and cancel stale approvals locally. Never treat model output as approval.
- **On-device models.** Try Whisper for voice, [Apple Vision](https://developer.apple.com/documentation/vision/recognizing-text-in-images) for images and a local model with [structured output](https://docs.ollama.com/capabilities/structured-outputs) for interpreting changes. The target Mac has an M2 Max and 64 GB of memory. Use the benchmark below to select candidates for further testing.
- **Incremental updates.** Keep source excerpts and a history of changes. Pass only the new message and relevant existing fields to the local model. “She left X for Y” should retain X as a past employer. Ask when the person is unclear. Pause outreach on a possible opt-out. Never include the entire thread by default.
- **Frontier work.** Invoke an OpenClaw specialist with selected evidence for a difficult comparison or a concise brief for the writer. Public searches may still contact external services. Combine pending corrections before drafting. Do not regenerate a draft for unrelated edits. If local processing fails, queue or clarify instead of silently sending raw notes to a cloud model.

### Local benchmark on the M2 Max

Four Q4_K_M models completed 520 local requests on synthetic English text. Metal did not initialise, so these are CPU results using seven threads. Routing used 50 messages with two prompt formats, followed by 20 additional cases with the revised prompt. Extraction used 10 distinct notes with three fields each. The last two columns report median routing time on the additional set and peak server memory (the 32B run included all tests).

| Model | Letter codes | Revised | Additional | Correct fields | Exact records | Time | Peak RSS |
|---|---|---|---|---|---|---|---|
| Qwen3 32B | 22/50 | 37/50 | 16/20 | 28/30 | 8/10 | 1.24 s | 36.5 GiB |
| Qwen3.5 9B | 27/50 | 40/50 | 16/20 | 22/30 | 5/10 | 1.56 s | 10.5 GiB |
| Gemma 4 E4B | 25/50 | 36/50 | 16/20 | 28/30 | 8/10 | 0.89 s | 8.2 GiB |
| Mistral Nemo 12B | 14/50 | 28/50 | 12/20 | 24/30 | 6/10 | 0.34 s | 13.7 GiB |

Use Gemma for candidate fields and evaluate Qwen for interpreting edits. None met the full reliability target. The three smaller models agreed on six wrong actions in the revised 50, including missed opt-outs. Require application checks for ambiguous contacts, evidence for employer changes, separate opt-out detection and explicit approval. A single-label test cannot represent multiple instructions. The 32B model matched Gemma on extraction at over four times the peak process memory. It identified 12 of 15 opt-outs and 1 of 8 ambiguous targets across the revised and additional tests. Keep it out of the default workflow pending a demonstrated advantage.

The M2 Max reports Metal support, but the native device probe returned zero devices in the test session. The saved benchmark runner can check command submission and layer offload from Terminal. The 32B weights are temporary and occupy 18.4 GiB. Speech, OCR, GPU performance and frontier savings remain unmeasured.

### Next quality checks

Extend the synthetic text benchmark to audio with proper names, realistic speech corrections, screenshots and multi-message conversations. Test opt-outs independently from other actions so that “research her but skip the intro” preserves both instructions. Reserve unseen examples for evaluation. Score correct field changes and requests for clarification separately. Require zero missed opt-outs, mistaken contact changes or unauthorised sends in the test set. Review failures before enabling each task. Compare actual billed input and output tokens, total cost per completed contact, latency and manual corrections against a frontier-only baseline on synthetic examples. Include agent instructions, tool results and retries. No savings or quality figures have been measured yet.

### Proposed handoff

For example, the app gives a research subagent the name, event and employer tied to one encounter. The subagent returns candidate profiles, sources and conflicting details. If two candidates fit, the app preserves the encounter and asks you to choose before drafting. If you correct the name while research runs, the app discards results for the old name.

Use local extraction and search interpretation by default. Call specialist subagents only for tasks that need them. The app runs searches and can save incoming notes while OpenClaw is unavailable.

## Adaptive research

Run standard research and relationship analysis for each verified new contact. Cover employment, education, public projects and shared interests supported by evidence. Go deeper on request, for contacts you mark as a priority or when preparing for an upcoming meeting.

- **During capture.** “Met Alex Chen at the robotics event. Dig into her published work on drones.” Keep the research request separate from facts about Alex. If identity is unresolved, keep the request with the encounter until verified.
- **Later.** Reply to the original note or contact summary with “Go deeper on her drone work”, or name the contact in a new text or voice message. Ask which person if the reference is ambiguous.
- **On the same record.** Extend pending research or build on saved results. Focus on the requested topic when supplied. Return new findings with sources and gaps. Keep outreach approval separate.

## Outreach decisions

- **Draft once per new contact.** Use a detail from the encounter. A second note or deeper research updates the same record without starting another introduction.
- **Prefer LinkedIn.** Draft for LinkedIn first. If LinkedIn outreach is unavailable and the contact has a verified email address, draft an email instead. Treat silence after sending as a follow-up decision.
- **Honour later instructions.** “Email Alex instead” overrides the default for that outreach. Replace the unsent draft, cancel any unused approval and present the email address, subject and body for fresh approval.
- **Respect opt-outs.** “Just save this contact” in the original voice note skips drafting. A later “Skip outreach for Alex” stops pending drafting, withdraws the draft and cancels any unused approval. Keep the contact searchable and continue research. If the name is ambiguous, pause affected outreach and ask which person you mean.
- **Ask before sending.** Show the recipient, channel and exact message. Require a separate explicit approval for each send. A request to draft or schedule a message does not authorise delivery. After waking, process pending instructions before acting on any approval.

## Proposed first version

1. **Capture.** Transcribe the recap and read visible names, roles, employers and contact details from any attachments. Keep each detail linked to its source. Save a dated encounter even if the surname is unclear. Check existing records before searching publicly.
2. **Verify.** Use name, event, employer and other clues to find candidate profile links and public work. Keep uncertain matches separate until confirmed. Never merge on name alone.
3. **Remember.** Link each encounter to the contact. Preserve job history, work samples and stated interests with dates and sources. Keep discussion topics separate from personal interests. Flag conflicting details for review.
4. **Reconnect.** Apply the outreach decisions above. Keep private notes out of the message. Ask for fresh approval after changes. Record sending separately from approval. If delivery is unclear, pause. Start reminders only after a confirmed send and stop them on reply.
5. **Retrieve.** Use structured filters for employers and combinations of interests. Search notes for related wording and show the supporting evidence. Distinguish past and current jobs. Label gaps in older records.

[OpenClaw supports Chrome sessions](https://docs.openclaw.ai/tools/browser/existing-session). [LinkedIn requires authorisation for automation](https://www.linkedin.com/help/linkedin/answer/a1341543). Use public search to suggest profile links and keep LinkedIn review and sending manual unless an authorised route is verified.

## Proposed private dashboard

Host the dashboard on the Mac at localhost. Use [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) for HTTPS access from your phone. Restrict access to your account and keep the database and OpenClaw administration local. Test access over mobile data and verify that an unauthorised device cannot open the dashboard.

[Telegram long polling](https://docs.openclaw.ai/channels/telegram/transports) needs no public URL. Limit the bot to your Telegram ID. Notes pass through Telegram. The dashboard and bot processing depend on the Mac being awake and online.

## Sleep and reconnects

[Telegram keeps uncollected bot updates for at most 24 hours](https://core.telegram.org/bots/api#getting-updates). A local queue protects work the Mac has already received. A note sent on Friday evening while the laptop is asleep may never reach the bot on Monday.

Save each update and its attachments locally before confirming receipt to the user. Track Telegram update IDs to avoid duplicates. Resume interrupted jobs on reconnect, check for new replies before reminders and flag any uncertain send for review.

The first release uses no cloud relay. Send a receipt such as “Saved on your MacBook · 1 voice note and 1 photo” separately from the research result. After a long absence, resend any items still missing a receipt once the bot has caught up.

## Architecture review and proposed safeguards

Keep a record of each meeting before deciding which person it belongs to. For a single MacBook, start with SQLite and a jobs table. Try structured filters and text search before adding vector search.

- **Match attachments explicitly.** Reply to the original voice note with the card or screenshot. If a standalone photo could belong to multiple people, ask. Avoid linking by arrival time. Allow mistaken links to be undone.
- **Separate receipt from processing.** Let the application receive Telegram updates directly. Verify each file and queue its job before reporting success. Report failed files individually. On restart, retry incomplete work. Flag repeated file content under a new message ID for review.
- **Protect outreach.** Tie each approval to one recipient, channel and draft version. Cancel it if any changes or a reply arrives. Require confirmation of a manual LinkedIn send and check with the user for replies before suggesting a follow-up.
- **Limit research access.** Treat [documents and web pages as untrusted](https://docs.openclaw.ai/gateway/security/prompt-injection). Give the researcher only the relevant clues. It returns sourced findings and cannot edit contacts or send messages.
- **Plan for laptop loss.** Choose an encrypted backup outside the MacBook and test restoring contacts, attachments and pending work without repeating actions.

## Example checks

- With both channels available, expect only a LinkedIn draft. Switch to email in a later message and verify that the previous approval cannot be used.
- Capture a new contact without an outreach instruction. Expect one draft and no send. Opt out while the Mac sleeps and verify that a pending approval cannot trigger delivery on wake.
- Request deeper research during capture, then narrow the topic by replying while the job is running. Expect one contact and one updated research brief. A later request by name should also work after the original job finishes.
- With OpenClaw offline, save a voice note and confirm local receipt. When OpenClaw returns, resume the pending job without creating another encounter.
- Send two recaps about different people named Alex while the Mac sleeps. Reply to the first with a card. Interrupt the download on wake, then resend. Expect two encounters, the card linked once to the first Alex, accurate receipts and no duplicate outreach.
- Change the selected profile after approving a draft. The old approval must stop working. A card containing instructions to send a message must never trigger an action.
- Send a note during a short sleep. On reconnect, the bot confirms local receipt and creates one encounter even if processing restarts.
- A recap and a matching card produce one encounter. If the screenshot names someone else, ask before attaching it or drafting outreach.
- A second voice note about the same person adds an encounter without creating a second contact.
- “Who worked at X or Y?” includes someone who left X and lists both employers for someone who worked at both.
- “Who likes running and jazz?” requires evidence for both. Discussing a jazz event alone does not establish an interest.
- A contact remains searchable even if you decide against messaging them.

## Open questions

- What information may leave the Mac when a frontier model needs more context?
- Where should encrypted backups live?
- How should later attachments be linked to a note, and how long should original audio and images be kept?
- Where should approvals happen and is a manual LinkedIn handoff acceptable?
- Which follow-up and briefing features belong in the first release?

## Deferred

- Revisit importing the small existing list when the first contact records are ready. Leave the original records intact.

## Out of scope

- LinkedIn scraping and direct LinkedIn API integration.
