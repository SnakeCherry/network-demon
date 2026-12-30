# Batch 11 · Private contact review

## Review and resume without updating live contacts

From the CLI project directory, substitute your export paths. Any subset of
the four [Batch 10 sources](BATCH10.md) works.

    uv run --locked python -m network_demon import-contacts --trial --apple /path/to/apple.vcf --samsung /path/to/phone.vcf

Open the printed loopback URL in a private browser window on the Mac.
Keep the URL private. Stop the server with Control-C. Each confirmed decision is saved immediately.
Open the same queue later without selecting any files.

    uv run --locked python -m network_demon review-contacts --trial

Rerunning the original import command also resumes the queue. Previously
linked, created and skipped records stay resolved. Accepted and rejected facts
keep their decisions. Unresolved cards, different sources and changed facts
may need attention. Decisions from older, closed in-memory trials cannot be recovered.

The default saved review is `~/.network-demon/notes.sqlite3.review.sqlite3`.
If you use --db, the review file sits beside that database with the suffix
.review.sqlite3. Use the same --db path each time. This file contains private
contacts and photos. Protect it and include it in your backups.

* **Identities** compares original and cleaned names, numbers, proposed school
  tags and photos. Link to an existing ID, create a separate profile or skip.
  Unnamed cards with useful phone or email data need an explicit link or skip.
* **Facts** lets you accept or reject imported note suggestions and conflicts.
  Check each source. Accepting a conflicting value retains existing values.
* **Photos & contacts** searches profiles and shows local photos.
  The viewer loads up to 25 records at once.

Trial and live queues are separate. Switching to --apply against another
database does not transfer decisions. To use your reviewed database directly,
pass its path to ordinary commands without --trial. For example,

    uv run --locked python -m network_demon --db ~/.network-demon/notes.sqlite3.review.sqlite3 contacts

For a direct live import, back up the live database, preview without --trial,
then add --apply to save.
Run `uv run --locked python -m network_demon review-contacts` to review persistent decisions.
Use one reviewer at a time. The web interface rejects stale queue versions.
Nothing here sends messages or contacts an external service.

## Private settings

Use --rules /private/path/rules.json or create contact-rules.local.json in
the repository root. This filename is ignored by Git. Keep a private backup.
Without a rules file domestic numbers and school labels are left unchanged.

```json
{
  "region": "GB",
  "education": {
    "River": ["River School"],
    "West College - North": ["North University", "West College"]
  }
}
```

Use trusted mappings only. A configured tag in parentheses or after a dash
adds undated education evidence on attachment. The original name stays on
the import receipt. A common school cannot prove that two people met.
Review your mappings before applying. Replaying a previously attached record
does not retroactively rename it or rewrite its accepted facts.

## Identity evidence

International numbers accept + or 00. The optional GB rule converts common
11-digit domestic numbers beginning 01, 02, 03, 07 or 08. Short, unusual
and other domestic formats require review. No suffix-only matches.
Evidence scores are ranking heuristics, not probabilities. Strong identifiers
add 65 points, while a local number alone contributes 35. Exact names add
30, shared first and last names 20, or similar spelling 10. Conflicting
numbers and emails lower the score. Spelling alone does not generate a
candidate. A score alone never authorises a link. Automatic linking requires
a single candidate, matching multiword name, shared strong identifier and
no conflicting facts. The existing duplicates command remains available.

## Photos and notes

Embedded base64 JPEG and PNG data are retained by content hash. Multiple
receipts may share one image. External photo URLs are never fetched. Other
formats and malformed images may be ignored. The database and its backups
contain sensitive plaintext. Protect them accordingly.

VCard NOTE lines labelled Likes, Interests, Company, Role, School, Education,
Employer, Met, Specialism or Expertise produce pending field suggestions.
Short unstructured lines are private note proposals. Longer lines stay in
the receipt. Contact notes never enter the action interpreter. Unstructured
notes and photos are excluded from mobile export. Structured facts you
approve can appear on mobile. An unresolved identity must be linked before
its notes enter the fact queue.

## Regression checks

    uv run --locked python -m unittest
    uv run --locked python -m benchmarks.import10
    uv run --locked python -m benchmarks.private11 --apple /path/to/apple.vcf --samsung /path/to/phone.vcf
    node benchmarks/review11.cjs

The private benchmark uses a temporary database and reports aggregates.
It verifies source hashes, preview rollback, replay after restart, image
hashes, graph stability, mobile profile totals, database integrity and
absence of invented meetings or tasks. Keep the resulting counts private.
The browser check uses the [Batch 9 driver](BATCH9.md) with fictional records.
It exercises saved trials, restart and reread, photo display, linking, fact acceptance, reload and
rejection of requests missing the expected origin. No real identity decisions
are implied by these checks.
