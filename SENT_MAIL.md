# Automatic sent mail summaries

On the Mac, open Files and choose **Sent Mail · MBOX**. Select a finished MBOX file or the folder containing one Apple Mail export. Use only your own sent folder. The importer treats the sender as you. Files can be up to 2 GiB.

Choose **Preview import** to check recipient counts and how many messages need analysis. Choose **Apply import** and leave the app open until the report appears. You can reuse the full export next time. The app skips processed messages and preserves reviewed summaries.

The local Mistral model drafts a short summary of each eligible new message and checks it against the text. Group emails describe what you sent to the group. A quoted reply can supply context when its sender address matches the sole recipient. Brief, sensitive or unsupported messages may have no summary. Automatic summaries can be wrong. Check the source email before relying on one.

The app stores recipient links, message identifiers as hashes, dates, role evidence and accepted summaries locally. The temporary MBOX is removed after processing. The Mac database also retains searchable subjects and decoded message text, including quoted history, for linked and pending recipients. Backups of the database include this text. Attachments are excluded. Phone snapshots omit both summaries and message text.

If analysis fails, contacts can still be imported. Check the local Mistral installation and reimport the same export to retry failed messages. Unresolved recipients stay in Review until linked or assigned a separate profile. Opening **Create separate profile** lets you name the person and add notes before saving their imported evidence.

Try “How do I know Jo Hall?”, “What did I email Jo Hall about?” or “Who did I email about robotics?” in desktop Chat. Topic questions search both summaries and original text. “Search emails for feedback” looks directly at email subjects and bodies, including quoted history. Put a phrase in double quotes to match the words in order. “Did I email Jo Hall about robotics?” narrows results to one person. Results include the date of the sent message and its subject.

Search only shows messages linked to active contacts. A forwarded passage is labelled as quoted text. A quoted reply can be attributed to the recipient when the first Outlook reply header matches the sole recipient’s address. This cannot recover inbox messages absent from the sent export.
