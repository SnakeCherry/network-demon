# Phase 14 · Profile checks and evidence history

Open the saved contact review on the Mac, then choose **Profile checks**.

    uv run --locked python -m network_demon review-contacts --trial

Omit --trial for the live database. They remain separate. For JSON output
use one of these commands with an actual contact ID in place of 12.

    uv run --locked python -m network_demon insights --trial
    uv run --locked python -m network_demon insights --trial --contact 12

## Review a profile

Checks are rebuilt from accepted evidence whenever the review loads. They
are ordered by what you can verify, without assigning probability scores.

1. **Conflicting evidence** shows an imported preference alongside an
   explicit dislike or past interest. An undated positive claim cannot
   reinstate an explicitly ended preference in search, the graph or the
   next mobile export. Explicit note preferences use capture time, with
   note ID as a tiebreaker. The original records remain available.
2. **Check history** lists differing employers. They can represent concurrent
   roles, outdated exports or a real job change. No role is silently ended.
   Explicitly former jobs remain historical evidence.
3. **Check freshness** flags work and positive interests last recorded at
   least 365 days ago. This is a review heuristic. The record date may be
   an import date and cannot establish when employment started or ended.
4. **Missing details** prompts for meeting context, expertise, interests or
   work. Enter a short verified value such as "solar power" and choose
   **Save detail**. This creates a sourced fact without inventing a meeting
   or sending a message. Use **Dismiss this check** to hide a suggestion
   with the same evidence. Dismissal leaves the facts untouched.

For incorrect evidence use the existing [note correction](README.md#resolve-identity-and-correct-a-profile)
or [claim revocation](BATCH8.md) workflow against the same database. For
saved trials the default database file is
`~/.network-demon/notes.sqlite3.review.sqlite3`. A fresh mobile export is
required to propagate changes to a phone.

## Explore connections

In **Photos & contacts** or **Profile checks**, expand **Evidence, history &
possible connections**. You can inspect recorded facts, changes by note date
and up to ten people sharing companies, education or specialisms. Exact
labels ignore case and spacing. Repeated copies of a fact add no ranking
weight. Recorded time overlap ranks first, then the number of shared contexts
excluding known non-overlap. Missing dates remain unknown. A shared interest
or institution alone cannot establish acquaintance. Held or blocked people
are excluded from suggestions. No outside data is fetched.

## Reduce repeat decisions

In **Facts**, identical pending imported values for the same person, field
and review revision share one decision. Inspect the listed sources and
quotes before accepting or rejecting the group. Each claim keeps its own
source and decision record. Distinct values remain separate. These controls
do not merge people or combine unrelated outreach approvals.

On `uv run --locked python -m benchmarks.phase14`, 100 synthetic profiles had 200 pending
import claims. Eighty pairs were identical. Twenty pairs differed. The
review presented 120 decisions, a 40% reduction for this fixture. It retained
all 200 sources. Reopening and replaying the exports preserved the tested
acceptance, rejection and dismissal. No notes or tasks were created.

Run `uv run --locked python -m unittest` for regression checks and
`node benchmarks/review11.cjs` for the isolated browser flow with the
[Batch 9 driver](BATCH9.md). The browser check saves a detail, dismisses a
gap and verifies both after server restart. All tests use fictional data.
