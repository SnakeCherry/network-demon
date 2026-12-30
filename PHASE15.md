# Phase 15 · Network Demon on Mac and phone

## Start on Mac

Open **Network Demon** from your Applications folder. It opens your default
browser and leaves a Network Demon menu in the macOS menu bar. Use **Open
Network Demon** to reopen the page, or **Quit Network Demon** to stop the
local service. Closing a browser tab leaves the service running.

The menu offers **Live contacts** and **Saved review**. Each has its own
database, browser storage and phone link. The first launch uses live contacts
unless only the saved review exists. Subsequent launches remember the
selected mode. Check the banner before importing. Decisions stay in the
selected database. Switching does not promote or merge databases. Sync any
queued items before switching. Close the previous tab when changing modes.

| Section | What to do |
|---|---|
| Network | Choose a profile or ask a question. Try “Who do I know at Oak?” then “Which of those went to North?” |
| Map | Search for a name. Select a person to recenter the map. Solid links represent recorded connections. Dashed links are shared contexts. Check the list for the evidence. |
| Capture | Type a note, record up to three minutes of speech or select a supported image or audio file. |
| Review | Choose Process inbox to transcribe, read images and interpret queued notes on the Mac. Inspect proposed details and verify identity before approval. Review reminders, facts, profile checks and corrections. |
| Files | Check connection status, sync, export approved profiles, import contacts or load a previously exported outbox. |

Contact imports support Apple and Samsung vCards and Google and LinkedIn CSV
exports. Choose one file, preview the totals and explicitly apply the import.
Open Review to resolve ambiguous identities. By design, processing includes
the shared local inbox. No messages are automatically delivered.

## Connect a phone

1. Open Tailscale and connect the Mac and phone to the same trusted private
   network. The network must permit [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve)
   and HTTPS. An administrator may need to enable those features.
2. On the Mac choose **Files → Enable phone**. Confirm only if you want the
   selected workspace accessible through that network. No public Funnel is
   configured. Existing port 9443 routes are left alone.
3. Scan the QR code with your phone. Open the page in a browser. Use the
   browser's **Add to Home Screen** option, launch from that icon while
   connected and wait for **Offline ready** plus a successful sync.
4. Check that the profile count matches your Mac. Try reopening offline.
   Use Files → Sync now after reconnecting. The app also retries while open.

The QR and URL are reusable access credentials. Anyone with the link and
access to the private network can read and edit the selected workspace.
Keep them private. **Stop phone access** or quit the Mac app to stop hosting.
Enable phone again after restarting. Stopping access does not erase previously
downloaded profiles or rotate the URL. Protect the device and its browser
history. Do not forward the URL or publish screenshots containing it.

## Offline behaviour

When disconnected, Network uses the downloaded profile copy and mobile
question patterns. The map and local capture still work. Deep graph queries,
contact import, model processing and authoritative review require the Mac.
Each captured item stays in IndexedDB until the Mac acknowledges its UUID.
A repeated upload is recognised by the existing receipt. Acknowledgement
means received for processing. Approval remains separate. No background
delivery is guaranteed when the app is closed. Export unsent items before
clearing browser data. An earlier standalone phone installation has separate
storage. Export its outbox and import the JSON in the new Files screen.

## Verification and limitations

Browser automation used fictional contacts, simulated audio, a desktop
viewport and a phone viewport with networking disabled and restored.
It exercised import preview, graph navigation, search, an evidence update,
offline capture, replay, and rejection of unrecognised origins and paths.
The packaged runtime test used local text inference, a temporary ledger,
QR generation, approval and follow-up recall. Physical phone use and a live
Tailscale proxy need verification on an enabled network. The application is
a browser workspace with a locally signed Mac launcher. It uses the Python
environment, native tools, private import rules and model paths on the build
Mac. Rebuild if those move. It is not a portable installer.

### Developer checks

    uv run --locked python -m unittest
    node benchmarks/workspace15.cjs
    node benchmarks/review11.cjs
    node benchmarks/phone9.cjs
    uv run --locked python mac/build.py
    uv run --locked python mac/smoke.py 'runs/Network Demon.app'

The browser checks use the [Batch 9 driver](BATCH9.md). The build uses the
macOS developer tools and produces a local application under ignored runs.
Keep the signed bundle, local runtime paths, databases, phone keys and real
exports out of source control.
