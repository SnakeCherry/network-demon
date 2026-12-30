# Automatic sent mail summaries

On the Mac, open Files and choose **Sent Mail · MBOX**. Select a finished MBOX file or the folder containing one Apple Mail export. Use only your own sent folder. The importer treats the sender as you. Files can be up to 2 GiB.

Choose **Preview import** to check recipient counts and how many messages need analysis. Choose **Apply import** and leave the app open until the report appears. You can reuse the full export next time. The app skips processed messages and preserves reviewed summaries.

The local Mistral model drafts a short summary of each eligible new message and checks it against the text. Group emails describe what you sent to the group. A quoted reply can supply context when its sender address matches the sole recipient. Brief, sensitive or unsupported messages may have no summary. Automatic summaries can be wrong. Check the source email before relying on one.

The app stores recipient links, message identifiers as hashes, dates, role evidence and accepted summaries locally. The temporary MBOX is removed after processing. The importer does not save full bodies or attachments in the database. Phone snapshots exclude the summaries.

If analysis fails, contacts can still be imported. Check the local Mistral installation and reimport the same export to retry failed messages. Unresolved recipients stay in Review until linked or assigned a separate profile. Opening **Create separate profile** lets you name the person and add notes before saving their imported evidence.

Try “How do I know Jo Hall?”, “What did I email Jo Hall about?” or “Who did I email about robotics?” in desktop Chat. Search covers summaries. The original emails remain in your mail archive.
