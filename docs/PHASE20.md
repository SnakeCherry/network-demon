# Phase 20 · Ask or speak

Open The Networker and type a question. For a voice message, tap the microphone, speak, then tap **Stop**. The recording appears in chat. Whisper on the Mac produces a transcript. Recognised questions get an answer in the same conversation.

* Try “Tell me about Jo”, “What does she do?” and “What did we speak about last?”
* Use **Save as note** on a transcript to put it in the existing capture queue. A spoken question by itself does not change a profile.
* On the Mac, ask “Who needs matching?” to confirm a chat owner or “What did you learn?” to check suggestions. **Next** leaves the current suggestion undecided. **Review** still has the full list.
* **Browse people and connections** opens the directory and graph.

## Voice and privacy

The Mac workspace and its paired browser keep chat recordings and transcripts in that browser’s IndexedDB. They survive a reload. Delete a clip or start a new chat to remove them. A saved note is a separate copy. Text chat history is session-only. Browser storage can be cleared by the device. Tap Stop to end a recording. Chat has no configured recording duration or audio upload size limit. Browser storage, memory and free disk space still apply. The Mac transcribes five-minute segments sequentially and joins them in order. Transcripts longer than 2,000 characters stay in Chat for review without automatically asking the language model.

Offline clips wait on the device. Reopen the paired workspace and reconnect to the Mac for transcription. The browser sends audio to the Mac's local Whisper process, which uses a temporary file. Audio does not become part of a profile. The standalone file-only client supports voice capture for export and has no transcription server.

## What the larger model does

From **Files**, choose **WhatsApp · multiple ZIPs for review** and **Mistral 12B**. Quick scans remain available without a model. Deep analysis can take several minutes on long exports. The local Mistral Nemo 12B worker reads overlapping blocks of timestamped dialogue. It receives speaker labels and message text, without a contact directory. Long, quoted, forwarded and sensitive-looking lines are skipped. A multi-window pass can miss relationships across distant messages.

Model suggestions must cite a phrase on the indicated line. Additional checks reject third-party statements and unconfirmed plans. At most five extra profile suggestions per chat enter review. The contact's statements can support a preference. The owner's statements can provide context for a shared event. Neither a model output nor a name alone can approve an identity.

For number-only chats, first-person introductions and greetings from the owner can suggest directory entries. Names must occur in an appropriate position in a message. An incompatible name blocks automatic linking. The review shows dates, alternative candidates and saved number differences. Reopening a previously reviewed chat retains its decision.

## Independent profile evaluation

The research subagent froze 18 fictional two-person chats with 16 target claims before the first Mistral evaluation. [PAED](https://aclanthology.org/2023.acl-long.544/) motivated speaker-specific evaluation. [LongMemEval](https://arxiv.org/abs/2410.10813) informed tests of changing preferences and abstaining when evidence is absent.

| First run | Correct | Extra | Precision | Recall | Exact profiles | Correct abstentions |
|---|---:|---:|---:|---:|---:|---:|
| Phase 19 | 6 | 2 | 75% | 37.5% | 8/18 | 5/6 |
| Phase 19 plus Mistral | 12 | 6 | 66.7% | 75% | 10/18 | 3/6 |

These figures count proposed facts as well as automatic saves. The initial Mistral pass took 21.33 seconds and raised review volume from two to twelve suggestions. Seven of the twelve were correct. One incorrect automatic save in both systems came from an earlier rule retaining a discontinued interest. New errors included a housemate’s attributes and a declined invitation.

After adding checks for speaker attribution, ended interests, agreement and participation, the rules alone found 7 of 16 with zero extras. Rules plus Mistral found 13 of 16 with zero extras on replay. All 13 matched the labelled evidence lines. Six were automatic and seven required review. The final run matched 15 of 18 profiles exactly, abstained in all six negative cases and missed two shared events and a lunch arrangement. The model evaluation took 20.95 seconds.

An interest proposal now needs matching evidence of enjoyment or an ending from the contact. Repetition across days without a preference cue can only support a recurring topic suggestion.

These corrections used the benchmark cases during development. A fresh evaluation is needed to estimate performance on new conversations. The original evaluator and pre-fix implementation are preserved at commit 9b9659d.

## Validation

The identity regression suite checks 16 fictional number-only chats. Six returned the expected manual candidate lists, ten abstained and none qualified for automatic linking. This tests the matching logic with simulated model outputs. It does not establish that any proposed person in a real chat is correct.

The voice browser test records synthetic speech through a simulated microphone, reloads while offline, reconnects, transcribes locally and checks the answer, playback, deletion and in-chat profile decisions. Run from mvp on the configured Mac.

```sh
uv run --locked python -m benchmarks.quality20
uv run --locked python -m benchmarks.identity20
uv run --locked python -m unittest
node benchmarks/voice20.cjs
node benchmarks/memory19.mjs
node benchmarks/memory17.mjs
node benchmarks/phone9.cjs
node benchmarks/workspace15.cjs
node benchmarks/review11.cjs
```
