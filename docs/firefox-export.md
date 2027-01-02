# Export chats on macOS

Double-click **Export WhatsApp Chats.command** or **Export LinkedIn Chats.command** in the repository root. Both update The Networker's Live contacts database on this Mac. The first run needs internet access to install Selenium and its Firefox driver via uv.

1. Finish any work in Firefox. Choose the Firefox profile containing the login in Terminal. Press Return for the default. Each launcher remembers the last choice separately. If that profile is open, quit Firefox with Command-Q and press Return.
2. Verify the account in the new Firefox window. Use English, maximize the window and wait for chats to sync. Choose All in WhatsApp or the desired LinkedIn inbox. Press Return in Terminal.
3. Leave the export window alone. Opening conversations may mark them read. Firefox closes when the run finishes. Use one launcher at a time. Check the totals in Terminal and refresh Review in The Networker.

Both tools use visible controls. They can only capture conversations available in the selected view. A changed page layout, missing history, or a login check can interrupt a run. Protect the unencrypted archives. The scripts use the selected Firefox profile in place and do not copy cookies or passwords. Use a single account per service and output directory.

## WhatsApp

ZIPs go into ~/Downloads/WhatsApp Exports. The launcher attempts Archived after the main list. It imports completed downloads automatically, even if a later chat fails, checks for duplicate ZIPs and identical transcripts, and uses the app's contact matching rules. Groups are skipped. Review holds uncertain matches and transcripts with unclear speakers. Web exports omit media and disappearing or view-once messages.

Each run downloads a fresh ZIP per chat. A changed transcript gets a new filename. Identical transcripts are skipped during import. The storage check distinguishes exact ZIP copies, identical transcripts with different packaging, and unverified downloads. Keep unverified downloads and any ZIP whose original packaging you need. Keep the internal archive alongside the database for full-message search. Run `./scripts/export-whatsapp --check-storage` to check again without Firefox. Nothing is automatically deleted. Use `--limit 1` to try one download, `--export-only` to skip import, or `--import-only` to process an existing folder.

## LinkedIn

JSON files in ~/Downloads/LinkedIn Conversations contain the visible messages, event text, profile heading and thread identifier. The exporter scrolls upward for history and works down the conversation list. The launcher scrolls down the left pane and waits at the loaded bottom for older rows. Progress is recorded in ~/Library/Application Support/Networker LinkedIn Export/last-run.log. Run separately for other inbox filters. The contact summary uses message counts and topic labels derived locally. A unique exact full name can match automatically. A profile URL can resolve namesakes. Unresolved or conflicting matches go to Review. Detected groups are skipped before writing JSON. Unchanged threads do not create new entries.

Use `./"Export LinkedIn Chats.command" --limit 1` to try one thread or `./"Export LinkedIn Chats.command" --import-only` to import saved JSON without Firefox.

### If WhatsApp pauses on a conversation

Look for **WhatsApp exporter v7** at launch. Run `./scripts/export-whatsapp --check` to verify the first chat up to the enabled Export button without downloading or importing. The first download prints every stage. Add `--verbose` to see them for all chats.

Terminal names the failed step without logging conversation text. Before a download starts, close any menus or dialogs, leave the chat list in place, and press Return to retry. Type q to stop. If a download has already started, the exporter stops on timeout to avoid assigning a late ZIP to another conversation. Check Firefox downloads before restarting. Completed transcripts are deduplicated on import.

### Direct chats only

WhatsApp also excludes detected communities and announcement groups. Both launchers skip detected group chats without counting them as failures. If the sidebar does not identify a group, the exporter may have to open it to check the header or menu, which can mark it read. WhatsApp also checks the speakers in a freshly downloaded transcript and discards temporary group downloads. Import-only runs exclude detected groups and leave existing downloads and previously imported records untouched. A group without distinguishing UI or sender information can be difficult to identify.

### Resuming and monitoring imports

Open Files in the desktop app to see counts for each launcher. After an interruption, rerun the same launcher with the same Firefox profile, output folder and inbox. Matching files are verified before reuse. WhatsApp resume keys use title and occurrence, so use --fresh after a rename, reorder of namesakes or account change. A completed run clears its checkpoint. --fresh does not remove exports.

The exporters still fetch whole histories on fresh runs. Import compares the recorded prefix before analysing appended messages. WhatsApp uses up to 12 prior lines for context and retains full archives for evidence. Changed or ambiguous histories may require a full scan.
