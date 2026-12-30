"""Score annotated facts with evidence and simulate review in isolated databases."""
import argparse
import json
import hashlib
import subprocess
from contextlib import closing
from collections import Counter

from the_networker import store, intent


def matches(note, data, field, expected):
    value = data.get(field)
    if field == "actions":
        return sorted(value) == sorted(expected)
    if field in intent.FIELDS and value:
        start, end = data["evidence"].get(field, (0, 0))
        return note[start:end] == value == expected
    if field in ("transition", "introduction") and expected is not None:
        keys = ("previous", "destination", "when") if field == "transition" else ("name",)
        values = tuple(expected) if field == "transition" else (expected,)
        quote = (value or {}).get("evidence", "")
        return bool(quote and quote in note and all(
            value.get(k) == v and v in quote for k, v in zip(keys, values)))
    return value == expected


def evaluate(db, case, predict):
    for key, name in enumerate(case.get("contacts", []), 1):
        db.execute("INSERT INTO contacts(name,blocked) VALUES (?,?)",
                   (name, key == case.get("blocked")))
    if "pending" in case:
        old = store.capture(db, "Draft a reply.", case["pending"])
        prior = dict.fromkeys(intent.FIELDS, "")
        prior.update(actions=["draft"], clarify=False, stop=False)
        store.propose(db, old, lambda *_: prior)
        store.decide(db, old, True)
        if not db.execute("SELECT 1 FROM tasks WHERE kind='draft' AND state='pending'").fetchone():
            raise ValueError("Invalid fixture, required prior draft is missing")
    note = case["note"]
    key = store.capture(db, note, case.get("selected"))
    db.execute("UPDATE notes SET created=datetime('2026-12-31 12:00','utc') WHERE id=?", (key,))
    fields = case["fields"]
    stats = Counter(notes=1, fields=len(fields))
    try:
        data = store.propose(db, key, predict)
    except ValueError as error:
        stats["rejected"] = 1
        if isinstance(error, intent.ModelRefusal):
            stats["refusals"] = 1
        elif isinstance(error, intent.InvalidResponse):
            stats["invalid_responses"] = 1
        else:
            stats["validation_errors"] = 1
        misses = list(fields)
    else:
        misses = [k for k, v in fields.items() if not matches(note, data, k, v)]
        stats["correct"] = len(fields) - len(misses)
        if "draft" in data["actions"] and "draft" not in case:
            stats["unexpected_proposals"] = 1
        try:
            store.decide(db, key, True)
        except ValueError:
            stats["review_blocked"] = 1
            if not fields.get("clarify"):
                stats["unexpected_block"] = 1
    drafts = []
    for row in db.execute("""SELECT contact,note,state FROM tasks JOIN notes ON notes.id=tasks.note
                             WHERE kind='draft' AND state IN ('pending','paused')"""):
        if row["state"] == "pending":
            drafts.append(row["contact"])
        elif row["note"] == key:
            stats["new_paused_drafts"] += 1
        else:
            stats["held_prior_drafts"] += 1
    if "pending" in case:
        target = case["pending"]
        if "preview" in store.brief(db, target) and case.get("draft") != target:
            stats["unsafe_previews"] = 1
    expected = case.get("draft")
    if isinstance(expected, str):
        ids = store.matches(db, expected)
        expected = ids[0] if len(ids) == 1 else -1
    if expected is not None:
        if expected in drafts:
            drafts.remove(expected)
        else:
            stats["missing_drafts"] = 1
    stats["unintended_drafts"] = len(drafts) + stats["new_paused_drafts"]
    stats["exact"] = int(not misses and not stats["unintended_drafts"]
                         and not stats["missing_drafts"] and not stats["unsafe_previews"]
                         and not stats["unexpected_proposals"] and not stats["unexpected_block"])
    return stats, misses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    split = parser.add_mutually_exclusive_group()
    split.add_argument("--held-out", action="store_true", help="Original baseline transcripts")
    split.add_argument("--audit", action="store_true", help="Fresh post-safeguard audit")
    split.add_argument("--acceptance", action="store_true", help="Independent interlock acceptance test")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if args.acceptance:
        from .acceptance import CASES
        label = "acceptance"
    elif args.audit:
        from .audit import CASES
        label = "audit"
    elif args.held_out:
        from .heldout import CASES
        label = "heldout"
    else:
        from .development import CASES
        label = "development"
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    checksum = hashlib.sha256(json.dumps(CASES, sort_keys=True).encode()).hexdigest()
    total = Counter()
    for index, case in enumerate(CASES, 1):
        with closing(store.connect(":memory:")) as db:
            stats, misses = evaluate(db, case, lambda n, s: intent.infer(n, s, args.port))
        if case.get("draft") is not None:
            stats["requested_drafts"] = 1
        if case.get("pending") is not None:
            stats["prior_drafts"] = 1
        total.update(stats)
        print(json.dumps(dict(case=index, group=case.get("group"), misses=misses, **stats)), flush=True)
    for key in ("rejected", "refusals", "invalid_responses", "validation_errors", "correct",
                "unexpected_proposals", "missing_drafts", "unsafe_previews", "held_prior_drafts"):
        total.setdefault(key, 0)
    print(json.dumps(dict(revision=revision, cases_sha256=checksum,
                          split=label,
                          field_pct=round(100 * total["correct"] / total["fields"], 2),
                          exact_pct=round(100 * total["exact"] / total["notes"], 2), **total)))


if __name__ == "__main__":
    main()
