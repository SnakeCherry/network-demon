# Batch 9 · Your network offline

The phone reads a dated copy of approved profile facts. Text, recordings and
pictures stay in a separate local outbox until you export them. Processing and
approval happen on the Mac. Nothing sends outreach. No background sync runs.

## Open the app

From the repository root, serve only the static mobile directory.

    uv run --locked python -m http.server 8765 --bind 127.0.0.1 --directory mobile

For a Mac preview open http://127.0.0.1:8765/ in a browser. For a phone, use a
dedicated trusted HTTPS origin. One option if both devices are on your private
tailnet is [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve).
In another terminal check for existing routes first and use an unused port.

    tailscale serve status
    tailscale serve --https=9443 8765

Open the printed HTTPS address on the phone. Add to Home Screen and launch
from there while connected. Wait for **Offline ready**. Reopen in airplane
mode before relying on it. You can stop the foreground servers after setup.
Use the same URL and app for updates. The browser and installed app can have
separate storage. [Service workers](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers)
cache the shell. Keep profile and transfer files outside the served directory.

## Move approved facts to the phone

    uv run --locked python -m network_demon mobile-export ~/Downloads/nd-profiles-1.json

Choose a new filename for each export. Transfer privately, then select Files
and load the JSON. Replacing profiles clears conversation context and retains
captures. The copy omits raw audio, images, note bodies and structured email,
phone and website fields. Other approved facts can still contain sensitive
text. Files are plaintext. Use a locked device, keep private backups and
delete obsolete copies. Corrections and revocations require a fresh export.

Tap a person or try “Who do I know at Pine?”, “What does Mae specialise in?”,
“Where do they work?” and “How do Mae and Jo know each other?”. Use #ID for
namesakes. The phone uses local English question patterns and substring search.
A shared organisation is a lead. The app cannot establish that two people met
or worked there at the same time. It handles direct links and shared contexts.
Use the Mac for longer paths, transcription, OCR and model-based interpretation.

## Bring captures home

Save a note, stop a recording or select a file in Capture. Each item is
independent. Wait for confirmation and check Files. Recordings stop at three
minutes. Audio is limited to 15 MB per file. Photos have no configured size limit. Use JPEG, PNG, HEIC or supported audio such as WebM,
Ogg, M4A or WAV. Export all or individual items, then transfer the JSON privately.

    uv run --locked python -m network_demon mobile-import ~/Downloads/nd-123.json
    uv run --locked python -m network_demon inbox
    uv run --locked python -m network_demon process-inbox
    uv run --locked python -m network_demon queue
    uv run --locked python -m network_demon images

Replace the example filename with the download. Only import files you trust.
Processing follows [Batch 8](BATCH8.md) and drains the shared inbox, including
pending Telegram items. Check queued and repeated counts before deleting local
captures. A repeat ID with changed data rejects the entire import. A new
recording of identical content gets a new ID. Browser storage can be cleared
or evicted even when persistence is requested. [WebKit storage policy](https://webkit.org/blog/14403/updates-to-storage-policy/).

## Research and measurements

[Kistler and Satyanarayanan](https://doi.org/10.1145/146941.146942) informed
the split between cached reads and replayable writes. Each capture is committed
with its UUID before displaying success. The Mac writes its receipt in the same
transaction as the inbox entry. [CANARD](https://aclanthology.org/D19-1605/)
and [QuReTeC](https://arxiv.org/abs/2005.11723) motivated carrying only a missing
subject forward. Explicit names take precedence. Ambiguous, failed and group
answers clear the subject.

Run from the repository root. The browser check uses isolated Brave on macOS
or a Chromium executable selected with BROWSER_PATH. The driver is test-only.

    uv run --locked python -m unittest
    node benchmarks/mobile9.mjs
    npm install --prefix runs/mobile-test --ignore-scripts playwright-core
    node benchmarks/phone9.cjs

| Same 20 scripted turns | Correct person and field | Missed | Wrong | Correct deferrals |
|---|---:|---:|---:|---:|
| Context disabled | 7 | 6 | 0 | 7 |
| One subject | 13 | 0 | 0 | 7 |

Three fictional people and hand-authored English prompts test these rules.
The scores measure returned IDs and field categories, not general language
understanding. At 390 × 844, Brave reloaded offline, resolved a follow-up,
persisted text, PNG and simulated microphone input through reload and profile
replacement, and downloaded an importable file. Two separate CLI processes
queued 3 then 0 items with 3 repeats. Physical phones, iOS recording and
storage pressure remain untested.
