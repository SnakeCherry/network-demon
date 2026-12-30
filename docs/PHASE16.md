# Phase 16 · Using a real contact network

Open The Networker from Applications. If an older tab still shows claim numbers, close all The Networker tabs and reopen it from the menu bar.

- **Network** lets you filter the entire directory by name. Open a person for a short introduction. Expand **Sources and dates** to check the record. A conversation topic alone says nothing about someone's expertise or preferences.
- **Files → Profile gaps** on Mac groups missing, dated, undated and multiple values. Check the underlying sources before assuming a job is current. Several values can reflect a change over time.
- **Files → Import to Mac** accepts LinkedIn ZIP archives. Only Connections.csv is read. A connection date does not date a job. Samsung organisation labels that exactly match a configured education alias count as education.
- **WhatsApp** on Mac accepts the paired TXT and Markdown ZIP format tested here. Check the other speaker and select their profile before applying. The Markdown heading identifies the speaker. The TXT provides US month/day/year timestamps and one line per message. Other formats, group chats, attachments and continuation lines are outside this parser. Check the preview count before applying.
- **Review** holds uncertain identities and suggested interests. A few strict first-person patterns save dated facts. A small topic list records discussion only. A repeated topic can suggest a preference for review. This will miss details outside the patterns. Replaying a recognised claim preserves the original decision and date.

Keep original archives locally. The importer stores summaries and line references, without message bodies. A preview never writes the proposed claims. Recheck the target on each new upload. Use the Mac to resolve profile errors.

## Connect a Samsung Galaxy over USB

Connect one authorised USB debugging device with Chrome installed. In Files on Mac choose **Connect Android by USB**. Wait for **Offline ready** and a successful sync on the phone. Keep the Chrome page or add a home screen shortcut. A paired phone can edit the workspace. Use a trusted device and protect its screen lock.

After unplugging, use the saved profiles offline. Reconnect the same way from Files and check the outbox reaches zero. Choose **Stop phone access** before disconnecting to remove the USB mapping. Quitting the Mac app stops the listener. The offline copy stays on the phone. USB and wireless use separate browser storage. Sync before switching. Wireless requires Tailscale Serve to be enabled by the network owner.

## Validation

The unit suite, workspace browser test, phone offline benchmark, saved review test and packaged Mac smoke test passed. On the physical Galaxy, Chrome reopened offline, answered a discussion question and sent one queued text capture once across repeated syncs. An isolated fictional chat checked that a marker in a message did not appear in the phone state. Live profile checks covered large directory filtering and narrative display on both devices. Physical microphone recording, home screen installation and wireless access remain unverified.

The synthetic extraction comparison in benchmarks/chat16.py uses ten short examples. Both tested models returned seven exact results, two false extractions and one miss. This small sample does not establish overall model accuracy. Spark received only synthetic inputs via SSH. The larger model was outside the available memory budget. Private extraction stayed on Mac.
