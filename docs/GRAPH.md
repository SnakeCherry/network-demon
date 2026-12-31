# An evidence-backed network

## Why the first map gave misleading answers

The previous implementation split the same question across several unrelated paths.
A contact import, WhatsApp tag or quick detail could create a Durham employer claim
from a name, school, address or meeting. Profile text called it current. The directory
treated every job title as a workplace. Compound search could combine a title in one
position with another employer. The map chose either a manual weight or a photo
weight and drew the first eight neighbours. Refreshing the contact list left an
open canvas bound to its old data.

The application already has the components needed to address these problems.
SQLite owns the reviewed claims, contact IDs, import receipts and version history.
Local language models propose assignments and search filters. A projection resolves
the approved facts into relationships and evidence. Views should consume that
projection, preserving the distinction between what was said and what was inferred.

## Institutions and roles

An institution can have both a study link and a work link to the same person.
A role qualifies a specific link. Search for the role at the institution checks
that one position supports both constraints. Loose titles are still searchable
on their own. Job searches recognise abbreviations such as Assistant Prof and
Asst. Prof. The wording in the original evidence remains unchanged.

* Work checks share an observation ID. The latest check date can have several
  positions. A check date is when the job was confirmed, not when it started.
* Contact imports use matching fields from the same receipt. Numbered organisation
  columns retain their pairings. Ambiguous older records are left unpaired.
* Each approved Chat update and each single-record export can bind one role to one
  organisation for a person. Conflicting candidates stay unpaired.
* A university email alone cannot establish employment or study. A student directory
  label or an academic signature on that same attached address provides dated,
  qualified evidence. An unknown university affiliation stays unclassified.
  To extend the institution dictionary, add an `institutions` object in local contact
  rules. Each institution name maps to an object with `aliases` and `domains` arrays.
* On opening an older ledger, automatic employer claims from the discontinued
  `import:durham-default` source are retired. Original versions remain in the
  evidence journal. Independently recorded jobs and corrections are retained.

## Research and design choices

[HyperRED (EMNLP 2022)](https://aclanthology.org/2022.emnlp-main.688/) motivates
qualifying a relation with information about that exact relation. In this application
a title belongs to a position. [ConTExT (Findings of EMNLP 2026)](https://aclanthology.org/2026.findings-emnlp.706/)
illustrates why graph constraints should be checked during retrieval. The app
checks source compatibility before it intersects role and employer matches.
[Zep (2025)](https://arxiv.org/abs/2501.13956) distinguishes changes to recorded
knowledge from changes in the world. The local evidence journal and explicit
date ranges already provide much of this distinction. No remote service is needed.

## What a relationship means

A friendship level and a dating status are two separate decisions about the
same unordered pair of contact IDs. Either person can be the starting point.
The local model reads the statement. Chat resolves both names, asks for a choice
when needed and waits for selection and approval. A relationship review expires
when its pair changes. If the same statement was previously filed as a single
profile detail, the review identifies the old note by source text and the other
person's full name. Accepting its replacement preserves the original in the
evidence journal. New decisions store when you recorded them. The date of a
message need not be when the relationship began or ended.

* A couple can also be friends. A breakup leaves their friendship untouched.
* “No longer friends” removes the active friendship. It also suppresses older
  suggestions from photos, shared contexts and indirect introductions.
  “Friends again” is a new decision. Media cannot restore the friendship.
* Previous shared memories and encounters remain available. Clearing an
  incorrect history marker allows regular evidence to appear again.
* Only a desktop session can see the dating and former relationship layer.
  Portable profile files and the phone's offline copy omit that layer.

The interactive projection keys links by identity, resolves plain names only
when unique, and refreshes when either the contact information or the private
layer changes. A save returns both contact IDs so the confirmation can take
you to the exact pair. Profile names remain the visible identifiers.

## Meeting people at an event

A meeting, an event organiser and a school are different facts. On the Mac a
short local model pass proposes a named meeting or shared school for each
memory with the owner present. It must copy the name from that memory. Chat
shows the proposed context before approval. A search for people met at an event
matches each whole encounter, including equivalent spacing. A conversation
about the event does not count as meeting there.

The search index references the memory and its version. Older memories are
checked in small batches during relevant searches. Editing the source
invalidates the old interpretation immediately. Deleting a memory removes its
entry. Participant tags from media alone never create school attendance or
meeting claims. The offline phone file omits these private memories.

In Chat, write an introduction or choose **Log a meeting**. Review the name,
event, discussion and next step. Pick the existing profile if you recognise it
or confirm a separate person. You can create a contact with just their name.
**Another person here** carries the event forward and clears everything
else. A meeting is evidence that you met, without specifying friendship.

## Identity when a name changes

A contact's primary key is the endpoint for a confirmed link. Both the old
wording and the current name remain available. Removing a contact from view
hides the link, restoring the contact brings it back, and an explicit merge
moves it to the surviving record. An older named connection is bound once
only when the evidence journal establishes a unique person at the time of
approval. Otherwise the profile asks for confirmation. Mentions in narrative
notes remain weaker evidence. A possible namesake across the record history
blocks automatic resolution of those mentions.

[TempEL](https://arxiv.org/pdf/2302.02500#page=21) separates entity identifiers
from evolving mentions. [DynamicER (EMNLP 2024)](https://aclanthology.org/2024.emnlp-main.762/)
studies how changes in language and entities affect linking. The local decision
to require review for ambiguous old links is deliberately conservative.
[MemTxn](https://arxiv.org/abs/2607.27834) and
[MemConflict](https://arxiv.org/abs/2605.20926) motivate checking revisions at
write time and testing both the record and the answer after corrections.

A promotion repeats the employer. A job move may repeat the title. In either
case the pair is new evidence. The local store compares the combination of
role and organisation for the same person and source record. Saving just the
new title leaves it unpaired. Another import of the same position adds source
references. [TGID (IJCNLP-AACL 2026)](https://aclanthology.org/2026.aacl-long.298/)
studies how to keep arguments tied to the correct event instance. Here, the
contact ID and source record provide a small, explicit boundary for that task.

## Preparing to meet someone again

Open **Quick brief** from a contact, a meeting receipt or an event result.
Ask Chat what to talk about when you see someone again, or request a briefing
on everyone from an event. One read of the current network supplies the
connections. Only two explicit links to the same contact ID make a mutual
contact. An actual introduction or recorded meeting can supply the owner's
side of that link. A photo, a school, matching surnames or an employer cannot.

Briefs separate conversation content from saved dates and sources. The Mac
can suggest a question using a phrase from a specific saved interaction.
Suggestions disappear with the conversation, and changing the evidence while
the model is working discards the result. An ended friendship or an outreach
hold pauses suggestions. Nothing is sent.

[PGMem](https://aclanthology.org/2026.emnlp-main.1891/) and
[GRACE-Mem](https://aclanthology.org/2026.akbc-1.21/) informed the choice to
retrieve person-specific evidence before generating a question and to keep
the source available for inspection.
