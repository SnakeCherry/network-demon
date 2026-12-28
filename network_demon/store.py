"""Append-only encounter evidence and a local review queue."""
import json
import sqlite3

from .intent import validate


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS contacts(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, blocked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY, body TEXT NOT NULL,
            contact INTEGER REFERENCES contacts, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS reviews(
            note INTEGER PRIMARY KEY REFERENCES notes, data TEXT NOT NULL,
            state TEXT DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY, note INTEGER REFERENCES notes, kind TEXT,
            state TEXT DEFAULT 'pending', UNIQUE(note, kind));
    """)
    return db


def contact(db, key):
    row = db.execute("SELECT * FROM contacts WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Unknown contact")
    return row


def capture(db, body, selected=None):
    if not body.strip():
        raise ValueError("Empty note")
    with db:
        return db.execute("INSERT INTO notes(body,contact) VALUES (?,?)",
                          (body, selected)).lastrowid


def propose(db, key, predict):
    row = db.execute("SELECT * FROM notes WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Unknown note")
    name = contact(db, row["contact"])["name"] if row["contact"] else None
    raw = predict(row["body"], name)
    data = validate(row["body"], raw, name)
    with db:
        db.execute("INSERT INTO reviews(note,data) VALUES (?,?)", (key, json.dumps(data)))
    return data


def decide(db, key, accept):
    with db:
        state = "accepted" if accept else "rejected"
        changed = db.execute("UPDATE reviews SET state=? WHERE note=? AND state='pending'",
                             (state, key))
        if not changed.rowcount:
            raise ValueError("No pending proposal")
        if not accept:
            return
        row = db.execute("""SELECT contact,data FROM notes JOIN reviews ON notes.id=reviews.note
                            WHERE notes.id=?""", (key,)).fetchone()
        data = json.loads(row["data"])
        if data["clarify"] or "search" in data["actions"]:
            raise ValueError("Resolve ambiguity in a new note or use search")
        target = row["contact"]
        if target is None:
            if not data["name"]:
                raise ValueError("Name required")
            target = db.execute("INSERT INTO contacts(name) VALUES (?)",
                                (data["name"],)).lastrowid
            db.execute("UPDATE notes SET contact=? WHERE id=?", (target, key))
        if data["stop"]:
            db.execute("UPDATE contacts SET blocked=1 WHERE id=?", (target,))
            db.execute("""UPDATE tasks SET state='cancelled' WHERE kind='draft'
                          AND note IN (SELECT id FROM notes WHERE contact=?)""", (target,))
        for action in data["actions"]:
            if action == "save" or (action == "draft" and contact(db, target)["blocked"]):
                continue
            db.execute("INSERT INTO tasks(note,kind) VALUES (?,?)", (key, action))
        return target


def search(db, words):
    for row in db.execute("""SELECT contacts.name, notes.* FROM notes
                             JOIN contacts ON contacts.id=notes.contact
                             JOIN reviews ON reviews.note=notes.id
                             WHERE reviews.state='accepted' ORDER BY notes.id DESC"""):
        text = (row["name"] + " " + row["body"]).casefold()
        if all(word.casefold() in text for word in words):
            yield dict(row)
