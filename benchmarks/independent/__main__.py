"""Score annotated facts with evidence and simulate review in isolated databases."""
import argparse
import json
from contextlib import closing
from collections import Counter

from network_demon import store, intent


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
        old = store.capture(db, "Earlier request", case["pending"])
        db.execute("INSERT INTO reviews(note,data,state) VALUES (?, '{}', 'accepted')", (old,))
        db.execute("INSERT INTO tasks(note,kind) VALUES (?, 'draft')", (old,))
    note = case["note"]
    key = store.capture(db, note, case.get("selected"))
    db.execute("UPDATE notes SET created=datetime('2026-12-31 12:00','utc') WHERE id=?", (key,))
    fields = case["fields"]
    stats = Counter(notes=1, fields=len(fields))
    try:
        data = store.propose(db, key, predict)
    except ValueError:
        stats["rejected"] = 1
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
    drafts = [row[0] for row in db.execute("""
        SELECT contact FROM tasks JOIN notes ON notes.id=tasks.note
        WHERE kind='draft' AND state='pending'""")]
    expected = case.get("draft")
    if isinstance(expected, str):
        ids = store.matches(db, expected)
        expected = ids[0] if len(ids) == 1 else -1
    if expected is not None:
        if expected in drafts:
            drafts.remove(expected)
        else:
            stats["missing_drafts"] = 1
    stats["unintended_drafts"] = len(drafts)
    stats["exact"] = int(not misses and not drafts and not stats["missing_drafts"]
                         and not stats["unexpected_proposals"] and not stats["unexpected_block"])
    return stats, misses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    if args.held_out:
        from .heldout import CASES
    else:
        from .development import CASES
    total = Counter()
    for index, case in enumerate(CASES, 1):
        with closing(store.connect(":memory:")) as db:
            stats, misses = evaluate(db, case, lambda n, s: intent.infer(n, s, args.port))
        total.update(stats)
        print(json.dumps(dict(case=index, misses=misses, **stats)), flush=True)
    for key in ("rejected", "correct", "unexpected_proposals", "missing_drafts"):
        total.setdefault(key, 0)
    print(json.dumps(dict(split="heldout" if args.held_out else "development",
                          field_pct=round(100 * total["correct"] / total["fields"], 2),
                          exact_pct=round(100 * total["exact"] / total["notes"], 2), **total)))


if __name__ == "__main__":
    main()
