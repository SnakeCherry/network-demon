# Local evidence and time

Keep one [SQLite database](https://www.sqlite.org/whentouse.html) while a single laptop owns writes. Take an [online backup](https://sqlite.org/backup.html) before upgrading. Open through store.connect, run evidence.audit, integrity_check and foreign_key_check, then repeat the import on a copy. Restore the backup with all writers stopped if verification fails. Reconcile any newer writes before restoring.

The source tables retain their original IDs. Each evidence_versions row identifies one version by origin, ordered primary key tuple and local ID. SQLite triggers capture inserts, changes and withdrawals in the source transaction. current_evidence selects the live versions, including pending items. Access must filter review state and contact visibility separately. Only domain records enter the journal. Operational queues, cursors and previews stay in place. Binary assets and external WhatsApp archives remain at their original locations. Keep them with database backups. A digest alone cannot restore lost bytes.

Treat the database and backups as sensitive. Edits and deletions retire versions and retain prior text locally. This is not secure erasure. Do not expose the journal to the phone or model wholesale. Before enabling sync, design explicit retention and purge policies covering backups. Add new domain tables via a schema migration and audit their key mappings. Avoid REPLACE on secondary unique keys, which can silently delete a different row.

## Design basis

- [W3C PROV](https://www.w3.org/TR/prov-sem/) motivates explicit links from derived statements to source entities. Next record parser versions and import runs for reproducible derivations.
- [Zep](https://arxiv.org/abs/2501.13956) separates event validity from system history. A baseline starts at migration. Never infer a historical database snapshot from message dates. Use version IDs to distinguish writes within the same millisecond.
- [Temporal QA research](https://aclanthology.org/2021.acl-long.520/) motivates evaluating simple date filters, ordering, overlapping intervals and multi-hop reasoning separately. Before expanding model access, measure citation correctness and abstention on ambiguous and contradicted evidence. Use a validated read-only plan and enforce visibility before retrieval.
- Benchmark local query latency and write contention before moving to a server database. Keep source IDs stable and rebuild any future search or vector index from permitted evidence.

## Desktop questions

- “Show timeline for Jo Hall” shows accepted claims, reviewed details, direct links, WhatsApp summaries and linked sent email subjects. Expand more results for older entries. E numbers identify local evidence_versions rows.
- “What did I know about Jo Hall as of 2026-12-31?” replays recorded versions through the UTC day. Currently hidden contacts remain hidden. This can show superseded facts. The timeline is an observation history, not a current-state assertion.
- “Who did I email in 2026-12?” uses message dates. “Who were friends with each other as of 2026-12-31?” uses recorded direct friendships.
- The internal temporal_edges view includes retired claims and friendships. Use temporal_graph.search for visibility-filtered answers. Reviewed periods preserve the stated year or month precision. Original message search remains separate.

## Compound questions on the desktop

Try “Who studied at Elm and discussed robotics on WhatsApp and by email?” or “Which friends of Jo Hall did I email about robotics in October 2026?”

Mistral sees the question and returns up to six filters. Read-only code evaluates a single intersection or union by active contact ID, with an optional calendar period for messages. Check the displayed interpretation before acting. Expand “More from” for the remaining citations. Each filter shows one matching example per person, prioritising recent evidence. A mention is evidence of wording, not agreement or endorsement.

WhatsApp excerpts use the linked archive digest and line number. Email excerpts come from stored normalised sent text or subjects, with separately attributed quoted replies when available. Reply dates cannot be established from the enclosing sent message. The application cannot certify complete inbox coverage. Profile and confirmed link references point to local records. Evidence retrieval cannot independently verify the truth of an imported claim.

Use explicit names and literal topics. Mixed AND/OR expressions, exclusions, and relative date ranges are unsupported in this path. Ask narrower questions if a filter cannot be verified. Private original searches require the desktop.
