# An evidence-backed network

## Why the first map gave misleading answers

The previous implementation split the same question across several unrelated paths.
A contact import, WhatsApp tag or quick detail could create a Durham employer claim
from a name, school, address or meeting. Profile text called it current. The directory
treated every job title as a workplace. Compound search could combine a title in one
position with another employer. The map chose either a manual weight or a photo
weight and drew the first eight neighbours. Refreshing the contact list left an
open canvas bound to its old data.

The application already has the components needed to address these problems.
SQLite owns the reviewed claims, contact IDs, import receipts and version history.
Local language models propose assignments and search filters. A projection resolves
the approved facts into relationships and evidence. Views should consume that
projection, preserving the distinction between what was said and what was inferred.

## Institutions and roles

An institution can have both a study link and a work link to the same person.
A role qualifies a specific link. Search for the role at the institution checks
that one position supports both constraints. Loose titles are still searchable
on their own. Job searches recognise abbreviations such as Assistant Prof and
Asst. Prof. The wording in the original evidence remains unchanged.

* Work checks share an observation ID. The latest check date can have several
  positions. A check date is when the job was confirmed, not when it started.
* Contact imports use matching fields from the same receipt. Numbered organisation
  columns retain their pairings. Ambiguous older records are left unpaired.
* Each approved Chat update and each single-record export can bind one role to one
  organisation for a person. Conflicting candidates stay unpaired.
* A university email alone cannot establish employment or study. A student directory
  label or an academic signature on that same attached address provides dated,
  qualified evidence. An unknown university affiliation stays unclassified.
  To extend the institution dictionary, add an `institutions` object in local contact
  rules. Each institution name maps to an object with `aliases` and `domains` arrays.
* On opening an older ledger, automatic employer claims from the discontinued
  `import:durham-default` source are retired. Original versions remain in the
  evidence journal. Independently recorded jobs and corrections are retained.

## Research and design choices

[HyperRED (EMNLP 2022)](https://aclanthology.org/2022.emnlp-main.688/) motivates
qualifying a relation with information about that exact relation. In this application
a title belongs to a position. [ConTExT (Findings of EMNLP 2026)](https://aclanthology.org/2026.findings-emnlp.706/)
illustrates why graph constraints should be checked during retrieval. The app
checks source compatibility before it intersects role and employer matches.
[Zep (2025)](https://arxiv.org/abs/2501.13956) distinguishes changes to recorded
knowledge from changes in the world. The local evidence journal and explicit
date ranges already provide much of this distinction. No remote service is needed.
