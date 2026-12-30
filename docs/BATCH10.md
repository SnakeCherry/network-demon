# Batch 10 · Populate your network

Import local files on the Mac. No accounts, remote lookups, model calls or
messaging are involved. Keep exports, backups and generated maps private.
The source repository is public. Never put contact data in it.

## Prepare the files

Create a private directory with `mkdir -p -m 700 ~/.network-demon/imports`.
Save one or more exports there. These are example filenames.

| Flag | File | Supported fields |
|---|---|---|
| --linkedin | Connections.csv | First Name, Last Name, URL, Email Address, Company, Position, Connected On |
| --google | Google-Contacts.csv | Name or component names, numbered email and phone fields, websites, organisation names and titles |
| --apple | Apple-Contacts.vcf | Formatted or structured names, email, telephone, organisation, title, role, URL |
| --samsung | Samsung-Contacts.vcf | Same vCard fields, including older quoted-printable names |

Use Samsung Contacts' **export to file** option and transfer the resulting
.vcf privately to the Mac. Use a contacts export, not a device backup. CSV
readers expect English headers and UTF-8. Extract LinkedIn's CSV from its
archive first. Apple and Samsung files may contain many cards. Unknown fields,
including photos and notes, are ignored. The readers cover common layouts,
not every vCard extension or language. Split files larger than 128 MiB.

## Preview, then apply

Run in the repository root. In zsh or Bash, omit lines for sources you lack.

```sh
folder="$HOME/.network-demon/imports"
files=(
  --linkedin "$folder/Connections.csv"
  --apple "$folder/Apple-Contacts.vcf"
  --google "$folder/Google-Contacts.csv"
  --samsung "$folder/Samsung-Contacts.vcf"
)
uv run --locked python -m network_demon import-contacts "${files[@]}"
```

Preview rolls back the contact transaction. The CLI can initialise an empty
database and schema. Counts show proposed creations, matches, conflicts,
ambiguous records, invalid rows and repeated records. People, companies,
shared companies and pending totals cover the whole resulting database.
Use --details for proposed fields and candidate IDs on a private terminal.
IDs of new contacts during preview are provisional.

Back up the database before applying. For example, with the default database
after preview, create a new private backup using SQLite.

```sh
(umask 077; sqlite3 "$HOME/.network-demon/notes.sqlite3" "VACUUM INTO '$HOME/.network-demon/pre-import.sqlite3'")
```

Check the backup succeeded. Choose a fresh filename for another backup.
When satisfied, explicitly approve the unambiguous rows.

```sh
uv run --locked python -m network_demon import-contacts "${files[@]}" --apply
uv run --locked python -m network_demon import-review
```

Each invocation is transactional. Invalid individual records are reported
and skipped. Structural file errors abort the batch. Older records remain
if missing from a later export. Replaying identical normalised records from
the same source is safe. Indistinguishable rows without strong IDs retain
their multiplicity within a file. Across files the same record can represent
a replay. Inspect namesakes before relying on counts.

## Resolve differences

A new identity is created when no indexed keys match. An automatic link needs
a matching full name, one candidate and a shared email, international phone
or LinkedIn profile. A shared first and last name, local phone or identifier
with a different name prompts review. No country code is guessed. Shared
family identifiers and recycled numbers still need judgment. Spelling changes
without overlapping identifiers may create duplicates. Use the existing
duplicates command for a later manual pass.

Choose one decision per pending row using actual IDs from import-review.
These examples use three different rows.

```sh
uv run --locked python -m network_demon resolve-import 12 --contact 3
uv run --locked python -m network_demon resolve-import 13 --new
uv run --locked python -m network_demon resolve-import 14 --skip
uv run --locked python -m network_demon claims --contact 3
```

Linking confirms the identity and adds new nonconflicting facts. Differing
values remain pending for [field review](BATCH8.md). Accepted facts keep
source labels. Attaching to an existing contact pauses pending drafts and
invalidates previews. Skips persist on replay. Import creates no encounters,
tasks or evidence that two people know each other.

## Inspect the graph

The graph is built from accepted evidence on demand. Replace the fictional
names and company with your own. Choose a fresh path for each snapshot.

```sh
uv run --locked python -m network_demon contacts
uv run --locked python -m network_demon ask 'Who do I know at Oak?'
uv run --locked python -m network_demon links 'Jo Hall' 'Ben May'
uv run --locked python -m network_demon graph --html "$HOME/.network-demon/network.html"
```

Organisation labels are compared ignoring case and repeated spaces.
A company link is undated. The LinkedIn connection date describes your
connection to the contact. It is not an employment start date. Regenerate
[the mobile copy](BATCH9.md) after reviewing imports.

## Validation

Run `uv run --locked python -m unittest` and `uv run --locked python -m benchmarks.import10`.
The synthetic workload used 1,000 names in each of four exports with
deliberately consistent identifiers. The Mac created 1,000 profiles,
matched 3,000 rows, found 50 shared companies and ignored all 4,000 rows on
replay. One local run took 0.23 seconds to apply and 0.14 seconds to replay.
This checks throughput and repeatability. Real-world identity accuracy and
device-specific export compatibility remain unmeasured.
