# The Networker reference

Run commands from the repository root. See the [documentation index](README.md) for feature guides and [model evaluations](EVALUATIONS.md) for benchmark results.

## Python setup

Install uv and run these commands from the repository root.

```sh
uv sync --locked
uv run --locked python -m unittest discover -s tests
uv run --locked python -m the_networker --help
```

uv manages Python 3.13 and installs semantic search by default. Build the standard
Mac app with `bash mac/build.sh`. It outputs `runs/The Networker.app` without
OpenCV or face models. For a lightweight CLI, use `uv run --locked --no-default-groups python -m the_networker --help` in a separate checkout.

Use `uv add` or `uv add --optional faces` / `uv add --group semantic` to change
dependencies. Commit pyproject.toml and uv.lock together. After setup, add
`--offline` to uv commands to use the local cache without network access.
The Mac launcher records the build environment’s interpreter for offline use.
Keep that environment in place and rebuild after moving the checkout.

## Timelines, introductions and related expertise

Read [Batch 7 results and limitations](BATCH7.md). Try a recap such as
“Maya Chen worked at Oak in London on the Risk team from 2018 to 2022.
She studied at Durham University from 2014 to 2017.” Inspect periods before
accepting. For finer detail use 2018-05 to 2022-03. City and team are optional.

```sh
uv run --locked python -m the_networker ask 'Where did Maya Chen study?'
uv run --locked python -m the_networker ask 'How do Maya Chen and Sam Cole know each other?'
uv run --locked python -m the_networker introduce 'Maya Chen'
uv run --locked python -m the_networker ask 'Who could introduce me to Maya Chen?'
```

Use introduce or ask for eligible routes. The older introductions command
lists historical offers, including unverified names. Check the direction,
evidence dates and current willingness before contacting anyone.

Optional related-meaning search runs offline with a previously cached
sentence-transformers/all-MiniLM-L6-v2 model. Provision the model separately.

```sh
uv run --locked python -m the_networker ask --semantic 'Who can help with town planning?'
```

## Speak a recap or ask a question

```sh
uv run --locked python -m the_networker note --record 20
uv run --locked python -m the_networker note --person "Maya Chen" --record 15
uv run --locked python -m the_networker ask --record 8
uv run --locked python -m the_networker ask 'How do Maya Chen and Daniel Park know each other?'
uv run --locked python -m the_networker ask 'Do I know anyone linked to Maya Chen?'
uv run --locked python -m the_networker ask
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
echo 'I met Maya Chen at London Tech Week. She specialises in robotics. She likes hiking.' | uv run --locked python -m the_networker note
# Review the proposed facts before accepting.
uv run --locked python -m the_networker accept 1
echo 'She loves jazz. We discussed sailing.' | uv run --locked python -m the_networker note --person 'Maya Chen'
# Check the second review and selected identity.
uv run --locked python -m the_networker accept 2
uv run --locked python -m the_networker person 'Maya Chen'
uv run --locked python -m the_networker who 'Who likes hiking and jazz?'
uv run --locked python -m the_networker who 'Who could help me with robotics?'
uv run --locked python -m the_networker who 'Who worked at Oak or Ash?'
uv run --locked python -m the_networker who 'Who can introduce me to Maya Chen?'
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
  uv run --locked python -m the_networker note --offline
uv run --locked python -m the_networker notes
```

Start your trusted llama.cpp build in a separate terminal. Replace the model
path with the first GGUF shard. Keep all shards together.

```sh
llama-server -m /path/to/model.gguf --host 127.0.0.1 --port 8080 -c 4096 -ngl 99 --reasoning off
```

Use the captured note ID below. Inspect the evidence and proposal before
accepting. Use `reject 1` to discard the proposal while keeping the source.

```sh
uv run --locked python -m the_networker interpret 1
uv run --locked python -m the_networker notes
uv run --locked python -m the_networker accept 1
uv run --locked python -m the_networker contacts
uv run --locked python -m the_networker search Jon Barclays
uv run --locked python -m the_networker tasks
```

For later encounters, supply an existing ID with `note --contact 1`. Without
an ID, accepting a named proposal creates a separate contact. An accepted opt-out blocks the chosen record and cancels active drafts.
The conservative English rules can overblock or miss wording. Evidence checks
verify substrings, not who said what. Reject incorrect proposals and capture
a corrected note. Search matches all terms within one accepted encounter.

Notes and decisions persist as plaintext in ~/.the-networker/notes.sqlite3.
The queue records requests only. No worker sends messages, performs research
or fires reminders.

## Voice notes and relationship review

Use a trusted local recording with ffmpeg and whisper-cli on PATH. The default
speech model is ~/.cache/openwhispr/whisper-models/ggml-base.bin. Override it
with --whisper-model. Temporary converted audio and transcript files are
removed after transcription. The original recording stays where it was.

```sh
uv run --locked python -m the_networker note --audio meeting.m4a --offline
uv run --locked python -m the_networker notes
uv run --locked python -m the_networker interpret 1
uv run --locked python -m the_networker queue
uv run --locked python -m the_networker accept 1
uv run --locked python -m the_networker profile 1
uv run --locked python -m the_networker brief 1
uv run --locked python -m the_networker introductions
uv run --locked python -m the_networker reconnect --days 90
uv run --locked python -m the_networker due
uv run --locked python -m the_networker done 1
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

Run `uv run --locked python -m the_networker holds` and read the original text. A null
contact means all contacts. Use the real note and contact IDs below.

* For a clear opt-out even if interpretation failed, run
  `uv run --locked python -m the_networker resolve-stop 3 --contact 1`. This permanently
  blocks that contact and cancels active drafts without accepting other facts.
* For a rejected or unprocessed note that you verified contains no opt-out,
  run `uv run --locked python -m the_networker dismiss-hold 3 --confirm-no-opt-out`.
  This discards interpretation of that note. Leave the hold in place if unsure.

Use `uv run --locked python -m the_networker paused` to see paused tasks, then review
`notes` through the latest note ID shown. Discard an unwanted task with
`uv run --locked python -m the_networker discard-draft 2`. To resume only task 2 after
reviewing through note 9, run
`uv run --locked python -m the_networker resume-draft 2 --through-note 9 --confirm-no-opt-out`.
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

## Local provider rehearsal

Use a pending accepted draft task ID. Supply the exact message or event title
on stdin. Verify the returned contact, address and content yourself. The CLI
does no address lookup. Each replacement invalidates the previous preview.

```sh
printf 'Hello Ann' | uv run --locked python -m the_networker preview 1 gmail ann@example.org
printf 'Coffee' | uv run --locked python -m the_networker preview 1 calendar ann@example.org --start 2027-01-01T10:00Z --end 2027-01-01T11:00Z --location Cafe
uv run --locked python -m the_networker preview-decision 2 simulate
```

Use the returned preview ID. Only approve with simulate after review.
Use uncertain to simulate a lost response without retry. Record reply or
cancel to retire the task. Start a fresh draft after either. LinkedIn takes
a profile as recipient and stays manual. No command contacts a provider.

## Review image evidence

Run `uv run --locked python -m the_networker image card.png` with Swift and Vision on macOS
or Tesseract elsewhere. Inspect the original, OCR, suggested name and contact IDs.
Check duplicates using `contacts` and `profile`. A suggestion can be wrong.
Use `attach-image 1 --contact 2 --name "Ann Lee"` only after verifying the ID
and exact name on a separate image line. Otherwise use `reject-image 1`.
Use `images` to revisit records. The ledger retains OCR, path and digest even
after rejection. Keep originals locally. Attachments add profile evidence only.
Handle any opt-out separately before further outreach.

## Local reminder watcher

Run `uv run --locked python -m the_networker watch --days 90 &` in a private terminal.
Leave the shell open. Stop with `kill $!` if still the latest background job.
For a scheduler use `watch --once`. Output is local JSON and can contain
private notes. No system service is installed. The watcher checks every
minute, including overdue reminders after wake. It reports each eligible
reminder and each inactive contact with approved topics once per local day
across normal restarts. Held and blocked contacts stay hidden from the watcher.
Use `dismiss-reminder 1` to retire a notice or `cancel-reminder 1` to withdraw
a plan by task ID. Both permanently remove it from due work.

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
uv run --locked python -m the_networker links "Maya Chen" "Daniel Park"
uv run --locked python -m the_networker links "Maya Chen" --depth 3
uv run --locked python -m the_networker graph --html my-private-map.html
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
uv run --locked python -m the_networker note --staged --audio recap.m4a \
  --image card.png --image screenshot.jpg --projector runs/qwen7-mmproj-F16.gguf
```

Use the installed llama-server on PATH or set ND_SERVER to a trusted build
supporting offline mode and Unix sockets. See the_networker/intake.py for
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
out of files, CLI arguments and commits. Run `uv run --locked python -m the_networker telegram`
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

Run one `uv run --locked python -m the_networker process-inbox --watch` worker in another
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

## Local photo matching in Mac Chat

To opt into face recognition, run the following from the project root.

```sh
bash mac/build.sh --faces
```

This uses `uv run --locked --extra faces` with a separate environment at
`runs/faces-env` and builds `runs/faces/The Networker.app`. Keep the environment
in place while using this build. Normal syncs leave it untouched.

The installer verifies OpenCV Zoo YuNet and SFace ONNX files and their licenses. The build copies them into the app. Recognition runs offline. Drag up to 12 JPEG, PNG or HEIC/HEIF photos into Chat or use the attachment button. Uploads preserve the original file without a photo size cap. Available memory and storage still apply. After upload, check the suggested names and leave unknown faces blank. Choose the document option for business cards. Only use photos you have permission to process.

A reference comes from a single detected face in an attached contact import or an explicitly remembered face. Only confirmed tags contribute to shared photo counts. The local database retains the photo digest, participant links and optional SFace vectors. The face review does not retain the uploaded original. Deleting that shared memory removes its tags and optional vectors for everyone. Imported contact photos remain in their original records. Matching uses a conservative cosine score and a separation check, not a probability or guarantee of identity. Chat and the map treat each confirmed pair as a likely connection. More distinct shared photos strengthen the suggestion, below a confirmed acquaintance. Explicit friendship labels take precedence.

## Names and conversation recaps in Chat

Ask to change a first name or surname. Chat shows the proposed full name before saving.
For a compound surname or a different name order, check the editable full name.

### Paste a conversation into Mac Chat

Copy a conversation from a messaging app, email or website. Paste the text into
Chat and press Enter. Shift+Enter adds a line. Include greetings, signatures and
speaker names when available. No particular platform or timestamp style is
required. The local model uses these clues and your configured owner name to
suggest who wrote each message.

Open **Check who said what** to compare the proposed speakers with **Original
paste**. Use **You** for yourself and a saved contact name for each other
speaker. Check quoted replies, forwarded messages and missing headers carefully.
If the model cannot verify the wording, review the original lines. Correct names
or message text, remove unwanted messages, then choose **Prepare recap**.

Check each proposed recap, resolve any name matches, tick the items you want
and choose **Save selected**. Only the approved recap and source references
go into the profile. Raw messages remain visible in the current Chat review
until saved, discarded or cleared. A confident prediction can still be wrong.

Paste up to 6,000 characters after link removal and up to 12 other participants
per exchange. Split longer threads by topic or drop a supported export instead.
The LinkedIn archive importer still retains topic labels and dates.

The [Networker Recall skill](../mobile/skills/networker-recall/SKILL.md) guides local
summaries and prepares the profile text. Expand **Sources and dates** for timing.

## Video connections

Use the face-enabled Mac build with FFmpeg installed. Drop up to 12 files into Chat
or choose them with the attachment button. MP4, MOV, M4V, WebM, MKV and AVI clips
are processed locally, one at a time. No audio is analysed.

The app samples roughly one frame per second. It groups similar faces and suggests
saved contacts. Check the previews, correct mistakes and leave unknown faces blank.
You can give separate appearances of the same person the same name. Faces in a
single frame must have distinct names. Short appearances may be missed, and
lookalikes may be grouped incorrectly.

Each confirmed pair in a video gains a possible link. A shared frame counts as
one shared photo. Separate shots in the same clip carry half that weight.
Appearing only in separate files adds no link. Explicit relationship
labels stay unchanged. The Mac discards the temporary video and saves its digest,
confirmed contacts and sampled frame numbers. Saving face vectors is optional.
Deleting the video memory removes its evidence for everyone tagged in that clip.

## Drop an export into Chat on your Mac

Use the + button or drop a file onto Chat. The Mac checks the contents before
choosing an importer. vCards, Google contact CSVs, LinkedIn connections and
archives, paired WhatsApp archives and sent MBOX files use their existing
preview and approval screens. Check the preview for what each importer retains.
For a conversation summary from LinkedIn, drop messages.csv separately.

The local language model can also read UTF-8 CSV, JSON, JSON Lines, plain text,
Markdown, iCalendar and ZIPs containing CSV, JSON, TXT or ICS files. It reads
up to 60 records or 6,000 characters at once. Single records over 6,000
characters need splitting. Text files can be up to 128 MiB and the selected
contents of a generic ZIP up to 32 MiB uncompressed. Large exports can take
time. Try one conversation first. The model can miss details across batches.

Open a finding to see an excerpt. Check the people, edit the wording and select
only the findings you trust. Add missing contacts in Chat before retrying.
Skip outdated facts or keep both values with their sources. An explicit source
date is used when supported and consistent across cited records. Otherwise
the saved date is the import date. A shared memory suggests a connection
without assigning a friendship. A calendar invitation does not prove attendance.

Select a repeated fact to attach another source. Matching ignores case, spacing
and trailing sentence punctuation within the same category and people.
Paraphrases may still need review. The Mac keeps a file fingerprint, filename,
source label and record numbers for approved AI findings. Keep the original
file if you need the complete text. Drafts expire after 30 minutes.

Ask Chat about a person to see conversation summaries, shared memories and
any proposed follow-up. Expand Edit details to check the supporting records.

### Finder runtime outside Documents

If the launcher stalls while opening the checkout's Python environment, build
with a dedicated uv environment. Run these commands from the project root.

```sh
support="$HOME/Library/Application Support/The Networker"
mkdir -p "$support"
if [ -f contact-rules.local.json ]; then
  cp -np contact-rules.local.json "$support/contact-rules.local.json"
fi
ND_FACE_ENV="$support/uv-faces" ND_RULES="$support/contact-rules.local.json" bash mac/build.sh --faces
```

Keep that environment in place. The installed app uses the separate rules file.
If you change the original rules, update the copy too.

### Updating relationships in Chat

Try “Jo is dating Sam West”, “Jo and Sam broke up but are still friends” or
“Sam and I aren’t friends anymore”. Check the two people, select the changes
you intend, then choose **Save selected**. **Show on graph** goes to that pair.
“Who is Jo dating?” reads the last confirmed status. To fix an earlier Chat
entry that appears as a note on one profile, repeat the original sentence.
Check that the review identifies the old detail before accepting a replacement.
The relationship editor also lets you correct or clear a status.

Past relationships are separate from the activity you shared. A new picture
can add to the record without restoring a friendship you marked as ended.
