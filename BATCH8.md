# Batch 8 · Voice, attachments and profile evidence

## Operation

The optional receiver uses a dedicated Telegram bot. Supply ND_TELEGRAM_TOKEN
through a secret manager and ND_TELEGRAM_OWNER as your numeric user ID in the
receiver environment only. Telegram handles bot content. Keep sensitive material
local. The Mac must poll while updates are available. [Telegram retains pending
updates for at most 24 hours](https://core.telegram.org/bots/api#getting-updates).
This is inbound only. No chat reply or outreach is sent.

Run these in separate terminals with the same local database and the Batch 7
model setup. Reply directly to the voice or text message with each image.

    uv run --locked python -m network_demon telegram
    uv run --locked python -m network_demon process-inbox --watch

Use telegram --once for one poll. Use process-inbox --capture-only to skip
interpretation. Inspect inbox, images and reviews locally. Retry a failed item
with retry-inbox ID. Check for opt-outs before using dismiss-inbox ID
--confirm-no-opt-out. Protect the database and backups as they contain raw media.
Keep the live SQLite file on the Mac, outside synced folders.

## Review

Verify the image and identity first. These illustrative IDs are independent.

    uv run --locked python -m network_demon images
    uv run --locked python -m network_demon attach-image 5 --contact 3 --name 'Jo Hall'
    uv run --locked python -m network_demon claims --contact 3
    uv run --locked python -m network_demon claim 7 accept --contact 3

Use reject for a pending claim or revoke for an accepted one. Review other
values before adding --confirm-difference. Use enrich-image ID to revisit
previously attached evidence after a correction. Repeated identical image
bytes do not create another vote. Email, phone and explicitly labelled fields
are proposals. Approval adds evidence without creating a meeting. Employer
claims are undated. Shared employers alone cannot establish acquaintance.

Optional enrich CONTACT --wikidata QID --confirm-identity fetches a manually
verified public identity and related entity labels from the [Wikidata API](https://www.wikidata.org/wiki/Wikidata:Data_access).
The service receives public IDs and request metadata. Contact names and private
notes stay local. A matching English name and human type are required but
cannot distinguish namesakes. Verify the identity independently. Tests mock
the public API. No public lookup runs on capture.

## Design and evaluation

* [Lee et al.](https://web.stanford.edu/~ouster/cgi-bin/papers/rifl.pdf) motivated
  recording durable message identifiers and completion alongside local effects.
  This protects replay in the local database. Downloads may repeat after failure.
* [Fellegi and Sunter](https://www.tandfonline.com/doi/full/10.1080/01621459.1969.10501049)
  motivated leaving uncertain links unresolved. The implementation uses a
  deterministic rule requiring separate exact name and known employer lines
  with a unique matching contact. It has no calibrated probabilities.
* [Buneman et al.](https://www.cis.upenn.edu/~sanjeev/papers/fsttcs00_data_provenance.pdf)
  motivated claim citations. [Dong et al.](https://www.vldb.org/pvldb/vol2/vldb09-pvldb47.pdf)
  motivated deduplicating repeated evidence. Re-encoded copies can still differ.

Run uv run --locked python -m benchmarks.batch8_enrich against the frozen baseline.
On 16 fictional OCR strings, the old sole candidate gave 3 correct IDs,
4 wrong suggestions, 4 missed IDs and 5 correct deferrals. The new rule gave
7 correct IDs and 9 correct deferrals. Neither approach attaches automatically.
These visible development cases measure matching only. Test unseen real
cards, misspellings and changed employers before inferring field accuracy.

For the local replay with the configured llama server, FFmpeg and macOS tools:

    mkdir -p runs/batch4
    say -v Samantha -o runs/b7.aiff 'Helen Moss likes pottery.'
    swift benchmarks/cards.swift
    sips -s format png runs/batch4/card.tiff --out runs/card7.png
    sips -s format png runs/batch4/chat.tiff --out runs/chat7.png
    uv run --locked python -m benchmarks.inbox8

Two runs took 4.95 and 4.78 seconds for six simulated deliveries, three
downloads, one voice review and two linked images across a restart.
The 200-delivery replay produced 100 captures in 0.16 and 0.15 seconds
versus 200 captures in a naive per-delivery control. Downloads were mocked.
Local speech, OCR and text inference ran on synthetic media. Live bot latency,
microphone quality, offline phone sync and battery usage remain unmeasured.
