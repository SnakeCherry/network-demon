# Sent mail summaries

The local MBOX importer links recipients by address and corroborated identity clues. Shared accounts are filtered and unresolved identities go to Review. An email sent to a group does not establish a friendship.

The initial analysis is a reviewed backfill. Future exports do not automatically generate prose. For a new batch, call network_demon.sent_mail.annotate with the database and a mapping from sent-mail receipt ID to message digest to a pair of kind and reviewed sentence. Use email_context for explicit relationship evidence and email_topic for an outgoing message or group topic. Check the sender of a quoted reply before attributing it. Use the date of the sent message as the source date.

Preview first with apply=False. Passing apply=True stores the summaries on the corresponding receipts and adds claims for attached contacts. Pending recipients inherit their summaries when linked. Replaying the same batch skips existing entries. The importer retains no full body or attachment in these records.

Use “How do I know Jo Hall?”, “What did I email Jo Hall about?” or “Who did I email about robotics?” in desktop Chat. Search covers reviewed summaries. Phone snapshots omit them.
