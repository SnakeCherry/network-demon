# From a question to a sourced answer

## Where the Durham query failed

The connected browser previously resolved some questions from its offline snapshot. The Mac then tried patterns for relationships, network search and individual profiles. “Who is currently studying at Durham?” matched the person lookup “Who is …”. The app looked for a person named “currently studying at Durham”. The local model used for importing messages never saw the question.

Durham evidence is also spread across education tags, relationship notes, dated student labels, work checks and the user’s default employer rule. A default is useful for organizing contacts. Using it to prove enrolment would include staff and other contacts.

## What runs now

Connected Chat on the Mac and paired phone sends a question to the Mac. An offline Mistral Nemo worker selects a read-only operation and a term drawn from the question. Explicit source searches, supported date filters and relationship queries retain their existing retrieval logic. The model sees the question, has no SQL or write access and cannot supply names as results. The app renders records retrieved by the Mac. If the worker is unavailable, the existing lookup routes remain available. The disconnected phone uses its last synced snapshot.

The student search separates dated student evidence since September from older or undated records. It accepts explicit study statements, covering study periods and student labels tied to an accepted Durham email address. A dated header is an observation, not proof that a person is still enrolled. A campus email address alone is insufficient. A contact can be opened from each result.

## Next changes, in order

1. **Keep the evidence behind every assertion.** Use a shared source table for file digest, import, message or page locator, author and timestamp. Keep raw text on the Mac. Link each fact to one or more evidence rows. Distinguish a direct correction, a quoted message, a model inference and a default rule. Preserve corrections on reimport.
2. **Represent changes over time.** Give each relationship a subject, predicate, object, known start and end, date observed and date recorded. Use an unknown endpoint when the source is silent. Preserve contradictory observations and make later corrections supersede their targets. Use one SQLite database with indexed views for the graph and text search so an edit updates both consistently.
3. **Support compound questions.** Extend the bounded planner with person IDs, relationship paths, date constraints, exclusions and evidence requirements. Check each proposed operation against the original question. Ask for clarification when a constraint cannot be represented. Retrieve graph candidates and supporting passages before generating prose. Require a valid source ID for every statement.
4. **Turn answers into a daily workflow.** Before a meeting, show the last meaningful exchange, a shared project and outstanding commitments with sources. Afterward, capture one note, resolve the people and show only uncertain changes for review. Keep relationship strength separate from shared institutions.
5. **Measure regressions.** Keep a fixed set of paraphrases, ambiguous names, former roles, conflicting dates and forwarded emails. Test which people are returned, what the dates mean and whether each citation actually supports its statement. Include edits, deletion, reimport and disconnected use.

The current planner selects one operation at a time. It does not yet combine arbitrary graph paths, time ranges and text conditions. The separate OCR and vision ingestion stages in the reference design matter for scanned sources, but cannot repair a routing error or a missing date.
