"""Append-only encounter evidence and a local review queue."""
import json
import re
import sqlite3

from datetime import date

from .pipeline import interpret
from . import relationships, identity, temporal, affiliations
from .outreach import direct_request


def connect(path, *, uri=False, check_same_thread=True):
    db = sqlite3.connect(path, uri=uri, check_same_thread=check_same_thread)
    db.row_factory = sqlite3.Row
    db.create_function("mentions", 2, lambda body, name: bool(
        re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)", body, re.I)))
    db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS whatsapp_archives(
            fingerprint TEXT PRIMARY KEY, digest TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS export_sources(
            ref TEXT NOT NULL,digest TEXT NOT NULL,label TEXT NOT NULL,question TEXT NOT NULL,
            PRIMARY KEY(ref,digest,label));
        CREATE TABLE IF NOT EXISTS contacts(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, blocked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS shared_events(
            id INTEGER PRIMARY KEY AUTOINCREMENT, value TEXT NOT NULL, quote TEXT NOT NULL,
            speaker INTEGER NOT NULL, version INTEGER DEFAULT 1, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS photo_events(
            event INTEGER PRIMARY KEY REFERENCES shared_events ON DELETE CASCADE,digest TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS video_sightings(
            event INTEGER REFERENCES photo_events ON DELETE CASCADE,contact INTEGER REFERENCES contacts,
            frame INTEGER NOT NULL, PRIMARY KEY(event,contact,frame));
        CREATE TABLE IF NOT EXISTS face_samples(
            event INTEGER REFERENCES photo_events ON DELETE CASCADE,contact INTEGER REFERENCES contacts,
            vector BLOB NOT NULL,PRIMARY KEY(event,contact));
        CREATE TABLE IF NOT EXISTS event_members(
            event INTEGER REFERENCES shared_events ON DELETE CASCADE,
            contact INTEGER REFERENCES contacts, PRIMARY KEY(event,contact));
        CREATE INDEX IF NOT EXISTS member_events ON event_members(contact);
        CREATE VIEW IF NOT EXISTS event_details AS
            SELECT -e.id AS id,m.contact,'memory' AS kind,e.value,e.quote,e.created,
                   'shared event '||e.id||' v'||e.version AS source
            FROM shared_events e JOIN event_members m ON e.id=m.event;
        CREATE TABLE IF NOT EXISTS memory_context(
            event INTEGER PRIMARY KEY REFERENCES shared_events ON DELETE CASCADE,version INTEGER NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('met','education','other')),place TEXT NOT NULL);
        CREATE VIEW IF NOT EXISTS indexed_events AS
            SELECT d.*,s.speaker,c.kind AS context_kind,c.place AS context_name
            FROM event_details d JOIN shared_events s ON s.id=-d.id
            LEFT JOIN memory_context c ON c.event=s.id AND s.version=c.version;
        CREATE TABLE IF NOT EXISTS friendships(
            a INTEGER NOT NULL REFERENCES contacts,b INTEGER NOT NULL REFERENCES contacts,
            weight INTEGER NOT NULL CHECK(weight IN (1,2,3)),updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY(a,b),CHECK(a<b));
        CREATE TABLE IF NOT EXISTS pair_status(
            a INTEGER NOT NULL REFERENCES contacts,b INTEGER NOT NULL REFERENCES contacts,
            kind TEXT NOT NULL,label TEXT NOT NULL,
            updated TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f','now')),
            quote TEXT, original_claim INTEGER,
            PRIMARY KEY(a,b,kind),CHECK(a<b),
            CHECK((kind='dating' AND label IN ('Dating','No longer dating'))
               OR (kind='friendship' AND label='No longer friends')));
        CREATE TABLE IF NOT EXISTS profile_dismissals(
            contact INTEGER REFERENCES contacts, fingerprint TEXT NOT NULL,
            decided TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(contact,fingerprint));
        CREATE TABLE IF NOT EXISTS contact_imports(
            id INTEGER PRIMARY KEY, source TEXT NOT NULL, digest TEXT NOT NULL,
            occurrence INTEGER NOT NULL, data TEXT NOT NULL, state TEXT DEFAULT 'pending',
            contact INTEGER REFERENCES contacts, UNIQUE(source,digest,occurrence));
        CREATE TABLE IF NOT EXISTS mail_messages(
            digest TEXT PRIMARY KEY, day TEXT NOT NULL, subject TEXT NOT NULL,
            sent TEXT NOT NULL, reply TEXT NOT NULL, history TEXT NOT NULL, is_group INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS mail_recipients(
            receipt INTEGER REFERENCES contact_imports ON DELETE CASCADE,
            message TEXT REFERENCES mail_messages, PRIMARY KEY(receipt,message));
        CREATE TABLE IF NOT EXISTS import_photos(
            digest TEXT PRIMARY KEY, payload BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS contact_icons(
            contact INTEGER PRIMARY KEY REFERENCES contacts, digest TEXT NOT NULL REFERENCES import_photos);
        CREATE TABLE IF NOT EXISTS import_photo_links(
            receipt INTEGER REFERENCES contact_imports, digest TEXT REFERENCES import_photos,
            PRIMARY KEY(receipt,digest));
        CREATE TABLE IF NOT EXISTS claims(
            id INTEGER PRIMARY KEY, contact INTEGER REFERENCES contacts, kind TEXT NOT NULL,
            value TEXT NOT NULL, quote TEXT NOT NULL, source TEXT NOT NULL, stamp TEXT NOT NULL,
            state TEXT DEFAULT 'pending', created TEXT DEFAULT CURRENT_TIMESTAMP, decided TEXT,
            UNIQUE(contact,kind,value,source));
        CREATE TABLE IF NOT EXISTS claim_targets(
            claim INTEGER PRIMARY KEY REFERENCES claims ON DELETE CASCADE,
            target INTEGER REFERENCES contacts);
        CREATE INDEX IF NOT EXISTS claims_for_target ON claim_targets(target);
        CREATE VIEW IF NOT EXISTS resolved_claims AS
            SELECT c.*,t.target AS bound_id,a.name AS bound_name
            FROM claims c LEFT JOIN claim_targets t ON t.claim=c.id
            LEFT JOIN active_contacts a ON a.id=t.target WHERE c.state='accepted';
        CREATE TRIGGER IF NOT EXISTS clear_claim_sources AFTER DELETE ON claims BEGIN
            DELETE FROM export_sources WHERE ref=CAST(OLD.id AS TEXT);
        END;
        CREATE TRIGGER IF NOT EXISTS clear_event_sources AFTER DELETE ON shared_events BEGIN
            DELETE FROM export_sources WHERE ref=CAST(-OLD.id AS TEXT);
        END;
        CREATE TABLE IF NOT EXISTS merges(
            old INTEGER PRIMARY KEY REFERENCES contacts, kept INTEGER REFERENCES contacts,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS cleanup_kept(
            contact INTEGER PRIMARY KEY REFERENCES contacts, fingerprint TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS deleted_contacts(
            contact INTEGER PRIMARY KEY REFERENCES contacts, deleted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE VIEW IF NOT EXISTS active_friendships AS
            SELECT * FROM friendships WHERE a NOT IN (SELECT contact FROM deleted_contacts)
            AND b NOT IN (SELECT contact FROM deleted_contacts);
        CREATE TABLE IF NOT EXISTS corrections(
            id INTEGER PRIMARY KEY, note INTEGER REFERENCES notes, kind TEXT NOT NULL,
            old TEXT NOT NULL, new TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS notes(
            id INTEGER PRIMARY KEY, body TEXT NOT NULL,
            contact INTEGER REFERENCES contacts, created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS reviews(
            note INTEGER PRIMARY KEY REFERENCES notes, data TEXT NOT NULL,
            state TEXT DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY, note INTEGER REFERENCES notes, kind TEXT,
            state TEXT DEFAULT 'pending', UNIQUE(note, kind));
        CREATE TABLE IF NOT EXISTS notices(
            kind TEXT, item INTEGER, day TEXT, PRIMARY KEY(kind,item,day));
        CREATE TABLE IF NOT EXISTS images(
            id INTEGER PRIMARY KEY, data TEXT NOT NULL, contact INTEGER REFERENCES contacts,
            state TEXT NOT NULL DEFAULT 'pending');
        CREATE TABLE IF NOT EXISTS previews(
            id INTEGER PRIMARY KEY, task INTEGER REFERENCES tasks, payload TEXT NOT NULL,
            state TEXT NOT NULL DEFAULT 'ready');
        CREATE TABLE IF NOT EXISTS draft_resumptions(
            task INTEGER REFERENCES tasks, through_note INTEGER REFERENCES notes,
            created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(task,through_note));
        CREATE TABLE IF NOT EXISTS tg_cursor(
            bot INTEGER PRIMARY KEY, next_id INTEGER NOT NULL, received INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS tg_inbox(
            id INTEGER PRIMARY KEY, bot INTEGER, event INTEGER, chat INTEGER, message INTEGER,
            kind TEXT NOT NULL, sent INTEGER, reply INTEGER, body TEXT, state TEXT NOT NULL,
            payload BLOB, digest TEXT, note INTEGER UNIQUE REFERENCES notes,
            image INTEGER UNIQUE REFERENCES images, error TEXT,
            UNIQUE(bot,event), UNIQUE(bot,chat,message));
        CREATE INDEX IF NOT EXISTS tg_digest ON tg_inbox(digest);
        CREATE VIEW IF NOT EXISTS outreach_holds AS
            SELECT notes.id AS note, CASE WHEN EXISTS (
                SELECT 1 FROM contacts c WHERE c.id<>notes.contact AND mentions(notes.body,c.name)
            ) THEN NULL ELSE notes.contact END AS contact FROM notes
            LEFT JOIN reviews ON reviews.note=notes.id
            WHERE reviews.state IS NULL OR reviews.state IN ('pending','rejected');
        CREATE VIEW IF NOT EXISTS effective_holds AS
            SELECT contact FROM outreach_holds UNION ALL
            SELECT NULL FROM tg_inbox WHERE kind IN ('voice','text') AND note IS NULL
            AND state <> 'dismissed';
    """)
    with db:
        definition=db.execute("SELECT sql FROM sqlite_master WHERE type='view' AND name='active_contacts'").fetchone()
        if not definition or 'deleted_contacts' not in definition[0]:
            db.execute('BEGIN IMMEDIATE')
            db.execute('DROP VIEW IF EXISTS active_contacts')
            db.execute("""CREATE VIEW active_contacts AS SELECT * FROM contacts
                          WHERE id NOT IN (SELECT old FROM merges)
                          AND id NOT IN (SELECT contact FROM deleted_contacts)""")
            db.execute('DROP VIEW IF EXISTS contact_memories')
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            # Pre-interlock ledgers may contain drafts created by substring matching.
            db.execute("UPDATE tasks SET state='paused' WHERE kind='draft' AND state='pending'")
            db.execute("PRAGMA user_version=1")
    from . import conversation_store
    conversation_store.migrate(db)
    from . import evidence
    evidence.migrate(db)
    from . import contact_links
    with db:
        contact_links.migrate(db)
    # Retire only the discontinued automatic rule. The journal preserves its
    # previous versions, while independent checks and corrections stay active.
    with db:
        db.execute("""UPDATE claims SET state='revoked',decided=CURRENT_TIMESTAMP
                      WHERE source='import:durham-default' AND kind='employer'
                      AND state IN ('accepted','pending')""")
    return db


def unresolved(db, target):
    # Materialize only unresolved rows before testing their computed scope.
    # Predicate pushdown otherwise runs mentions() on already accepted notes.
    return bool(db.execute("""WITH scopes AS MATERIALIZED (SELECT contact FROM effective_holds)
                              SELECT 1 FROM scopes WHERE contact IS NULL OR contact=? LIMIT 1""",
                           (target,)).fetchone())


def held(db, target):
    return unresolved(db, target) or bool(db.execute("""
        SELECT 1 FROM tasks JOIN notes ON tasks.note=notes.id
        WHERE kind='draft' AND state='paused' AND contact=? LIMIT 1""", (target,)).fetchone())


def _pause_drafts(db):
    """The model and the review path can only tighten the interlock."""
    db.execute("""WITH scopes AS MATERIALIZED (SELECT contact FROM effective_holds)
                  UPDATE tasks SET state='paused'
                  WHERE kind='draft' AND state='pending' AND EXISTS (
                      SELECT 1 FROM scopes h JOIN notes n ON n.id=tasks.note
                      WHERE h.contact IS NULL OR h.contact=n.contact
                  )""")


def resume_draft(db, task, through_note):
    """Resume one exact local task after explicit review of the current ledger."""
    with db:
        changed = db.execute("""UPDATE tasks SET state='pending'
            WHERE id=? AND state='paused' AND kind='draft'
            AND ?=(SELECT max(id) FROM notes)""", (task, through_note))
        if not changed.rowcount:
            raise ValueError("No paused draft or new notes arrived. Review again")
        row = db.execute("""SELECT n.contact,n.body,r.data FROM tasks t JOIN notes n ON n.id=t.note
                            JOIN reviews r ON r.note=n.id WHERE t.id=? AND r.state='accepted'""",
                         (task,)).fetchone()
        if not row:
            raise ValueError("Draft lacks an accepted source")
        target = row["contact"]
        person = contact(db, target)
        data = json.loads(row["data"])
        if (person["blocked"] or unresolved(db, target) or data.get("stop") or data.get("clarify")
                or "draft" not in data.get("actions", [])
                or not direct_request(row["body"], data.get("name"), person["name"])):
            raise ValueError("Draft is blocked, unresolved or lacks a direct request")
        db.execute("""UPDATE tasks SET state='superseded' WHERE kind='draft' AND id<>?
                      AND state IN ('paused','pending') AND note IN
                      (SELECT id FROM notes WHERE contact=?)""", (task, target))
        db.execute("INSERT INTO draft_resumptions(task,through_note) VALUES (?,?)", (task, through_note))


def discard_draft(db, task):
    with db:
        changed = db.execute("""UPDATE tasks SET state='cancelled'
            WHERE kind='draft' AND state IN ('paused','pending') AND id=?""", (task,))
        if not changed.rowcount:
            raise ValueError("No active draft")


def dismiss_hold(db, key):
    """Explicitly attest that an offline or rejected note contains no opt-out."""
    with db:
        changed = db.execute("""INSERT INTO reviews(note,data,state)
            SELECT id,'{}','dismissed' FROM notes WHERE id=?
            ON CONFLICT(note) DO UPDATE SET state='dismissed' WHERE state='rejected'""", (key,))
        if not changed.rowcount:
            raise ValueError("Only an unprocessed or rejected note can be dismissed")


def _block(db, target):
    db.execute("UPDATE contacts SET blocked=1 WHERE id=?", (target,))
    db.execute("""UPDATE tasks SET state='cancelled' WHERE kind='draft' AND state IN ('pending','paused')
                  AND note IN (SELECT id FROM notes WHERE contact=?)""", (target,))


def resolve_stop(db, key, target):
    """Manually resolve a hold without accepting any model facts."""
    with db:
        contact(db, target)
        changed = db.execute("""INSERT INTO reviews(note,data,state)
            SELECT id,'{}','opt-out' FROM notes WHERE id=?
            ON CONFLICT(note) DO UPDATE SET state='opt-out' WHERE state IN ('pending','rejected')""", (key,))
        if not changed.rowcount:
            raise ValueError("No unresolved hold for that note")
        db.execute("UPDATE notes SET contact=? WHERE id=?", (target, key))
        _block(db, target)


def contact(db, key):
    row = db.execute("SELECT * FROM active_contacts WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Unknown contact")
    return row


def capture(db, body, selected=None, *, inbox=None):
    if not body.strip():
        raise ValueError("Empty note")
    with db:
        if selected is not None:
            if not db.in_transaction:
                db.execute("BEGIN IMMEDIATE")
            contact(db, selected)
        key = db.execute("INSERT INTO notes(body,contact) VALUES (?,?)",
                         (body, selected)).lastrowid
        if inbox is not None:
            changed = db.execute("""UPDATE tg_inbox SET note=?,state='captured',error=NULL
                             WHERE id=? AND note IS NULL AND state='queued'""", (key, inbox))
            if not changed.rowcount:
                raise ValueError("Inbox message already captured or unavailable")
            db.execute("""UPDATE notes SET created=datetime(
                         (SELECT sent FROM tg_inbox WHERE id=?),'unixepoch') WHERE id=?""", (inbox,key))
        _pause_drafts(db)
        return key


def propose(db, key, predict):
    row = db.execute("SELECT *, date(created, 'localtime') AS day FROM notes WHERE id=?", (key,)).fetchone()
    if not row:
        raise ValueError("Unknown note")
    name = contact(db, row["contact"])["name"] if row["contact"] else None
    raw = predict(row["body"], name)
    known = set()
    if name and "no longer" in row["body"].casefold():
        prior = profile(db, row["contact"])["relationship"]
        known = {entry["value"].casefold() for entry in prior.get("likes", [])}
    data = interpret(row["body"], raw, name, date.fromisoformat(row["day"]), known_likes=known)
    data["observations"] = relationships.extract(row["body"], name or data["name"])
    data["periods"] = temporal.extract(row["body"], name or data["name"], data)
    temporal.reconcile(row["body"], data, date.fromisoformat(row["day"]))
    if not name and data["name"]:
        data["candidates"] = identity.suggestions(db, data["name"])
        data["matches"] = candidates(db, data["name"])
        if data["matches"] and (data["stop"] or set(data["actions"]) - {"save"}):
            data["clarify"] = True
            data["questions"].append("Select an existing contact with --contact or give a distinct name.")
    if data["clarify"] or (name and contact(db, row["contact"])["blocked"]):
        data["actions"] = [a for a in data["actions"] if a != "draft"]
    with db:
        db.execute("INSERT INTO reviews(note,data) VALUES (?,?)", (key, json.dumps(data)))
    return data


def decide(db, key, accept, *, link=None, confirm_new=True):
    with db:
        state = "accepted" if accept else "rejected"
        changed = db.execute("UPDATE reviews SET state=? WHERE note=? AND state='pending'",
                             (state, key))
        if not changed.rowcount:
            raise ValueError("No pending proposal")
        if not accept:
            return
        row = db.execute("""SELECT contact,body,data FROM notes JOIN reviews ON notes.id=reviews.note
                            WHERE notes.id=?""", (key,)).fetchone()
        data = json.loads(row["data"])
        if data["clarify"] or "search" in data["actions"]:
            raise ValueError("Resolve ambiguity in a new note or use search")
        target = row["contact"]
        if link is not None:
            if target or data["stop"] or data["actions"] != ["save"] or not data["name"]:
                raise ValueError("Only unassigned save-only notes can be linked")
            contact(db, link)
            target = link
            db.execute("UPDATE notes SET contact=? WHERE id=?", (target, key))
        selected = contact(db, target)["name"] if target else None
        if "draft" in data["actions"] and not direct_request(row["body"], data["name"], selected):
            raise ValueError("Recapture a direct draft request for one recipient")
        if target is None:
            if not data["name"]:
                raise ValueError("Name required")
            if (data["stop"] or set(data["actions"]) - {"save"}) and candidates(db, data["name"]):
                raise ValueError("Matching contact found. Recapture with --contact")
            if not confirm_new and identity.suggestions(db, data["name"]):
                raise ValueError("Possible existing person. Accept with --contact ID or --new")
            target = db.execute("INSERT INTO contacts(name) VALUES (?)",
                                (data["name"],)).lastrowid
            db.execute("UPDATE notes SET contact=? WHERE id=?", (target, key))
        if data["stop"]:
            _block(db, target)
        for action in data["actions"]:
            if action == "save" or (action == "draft" and contact(db, target)["blocked"]):
                continue
            state = "paused" if action == "draft" and held(db, target) else "pending"
            db.execute("INSERT INTO tasks(note,kind,state) VALUES (?,?,?)", (key, action, state))
        return target


def search(db, words):
    for row in db.execute("""SELECT contacts.name, notes.* FROM notes
                             JOIN active_contacts contacts ON contacts.id=notes.contact
                             JOIN reviews ON reviews.note=notes.id
                             WHERE reviews.state='accepted' ORDER BY notes.id DESC"""):
        text = (row["name"] + " " + row["body"]).casefold()
        if all(word.casefold() in text for word in words):
            yield dict(row)


def candidates(db, name):
    """Treat partial names as ambiguous for actions, never as verified matches."""
    words = set(name.casefold().split())
    found = []
    for row in db.execute("SELECT id,name FROM active_contacts"):
        other = set(row["name"].casefold().split())
        if words <= other or other <= words:
            found.append(row["id"])
    return found


def matches(db, name):
    return [row["id"] for row in db.execute("SELECT id,name FROM active_contacts")
            if row["name"].casefold() == name.casefold()]


def _encounter(row, person, corrections):
    item = dict(row)
    data = json.loads(item.pop("data"))
    item["facts"] = {k: data[k] for k in ("employer", "former", "interest",
                     "transition", "introduction") if data.get(k)}
    if "observations" in data:
        item["observations"] = data["observations"]
    else:
        item["observations"] = [dict(value, derived=True) for value in
                                relationships.extract(item["body"], person["name"])]
    item["periods"] = data.get("periods")
    if item["periods"] is None:
        item["periods"] = [dict(period, derived=True) for period in
                           temporal.extract(item["body"], person["name"], item["facts"])]
    item["corrections"] = corrections
    for change in item["corrections"]:
        identity.apply_change(item, change)
    return item


def network_profiles(db, *, include_edges=False):
    """Read a consistent projection without fetching images or running per-person SQL."""
    db.execute("SAVEPOINT network_snapshot")
    try:
        people = {}
        for row in db.execute("""SELECT a.id AS person,a.name,a.blocked,c.*,
                                 NULL AS speaker,NULL AS context_kind,NULL AS context_name FROM active_contacts a
                                 LEFT JOIN resolved_claims c ON c.contact=a.id
                                 UNION ALL
                                 SELECT a.id,a.name,a.blocked,e.id,e.contact,e.kind,e.value,e.quote,e.source,
                                        '', 'accepted',e.created,NULL,NULL,NULL,e.speaker,e.context_kind,e.context_name
                                 FROM indexed_events e JOIN active_contacts a ON a.id=e.contact
                                 ORDER BY 1,4"""):
            person = people.setdefault(row['person'], dict(id=row['person'], name=row['name'],
                                       blocked=row['blocked'], history=[], claims=[]))
            if row['id'] is not None:
                person['claims'].append(dict(row))
        holds = {row[0] for row in db.execute("""
            SELECT contact FROM effective_holds UNION ALL
            SELECT contact FROM notes JOIN tasks ON tasks.note=notes.id
            WHERE kind='draft' AND state='paused' AND contact IS NOT NULL""")}
        from itertools import groupby
        notes = db.execute("""SELECT n.id,n.created,n.body,r.data,n.contact,c.id AS amendment,
                                  c.kind,c.old,c.new,c.created AS amended FROM notes n JOIN reviews r ON r.note=n.id
                               LEFT JOIN corrections c ON c.note=n.id
                               WHERE r.state='accepted' AND n.contact IN (SELECT id FROM active_contacts)
                               ORDER BY n.id,c.id""")
        for _,rows in groupby(notes,lambda row: row['id']):
            batch = list(rows)
            row = batch[0]
            person = people[row['contact']]
            edits = [dict(id=c['amendment'],note=row['id'],created=c['amended'],kind=c['kind'],
                          old=c['old'],new=c['new']) for c in batch if c['amendment']]
            note = {k: row[k] for k in ('id','created','body','data')}
            person['history'].append(_encounter(note,person,edits))
        from . import social
        social.suppress(db,people)
        affiliations.attach(db,people)
        if include_edges:
            citations, links = {}, []
            for origin,key,eid,target,weight,stamp in db.execute("""
                    SELECT origin,json_extract(locator,'$[0]'),id,NULL,NULL,NULL
                    FROM current_evidence WHERE origin IN ('claims','notes')
                    UNION ALL
                    SELECT 'friendships',person,evidence_id,target,weight,observed_at
                    FROM temporal_edges WHERE retired_at IS NULL AND weight IS NOT NULL"""):
                if origin == 'friendships':
                    links.append((key,target,weight,stamp,eid))
                else:
                    citations[origin,key] = eid
            from . import chat_people
            legacy=[(key,e) for key,p in people.items()
                    if not p.get('former_owner_friend')
                    for e in p['claims'] if e['kind']=='relationship'
                    and e['value'].casefold() in ('acquaintance','friend','close friend')]
            if legacy:
                owner=chat_people.primary(db)
                latest={}
                for key,e in legacy:
                    if owner and key!=owner:
                        latest[key]=max(latest.get(key,('',0,None)),(e['created'],e['id'],e))
                for key,(_,ref,e) in latest.items():
                    weight=('acquaintance','friend','close friend').index(e['value'].casefold())+1
                    links.append((*sorted((key,owner)),weight,e['created'],citations['claims',ref]))
    finally:
        db.execute("RELEASE network_snapshot")
    for key, person in people.items():
        person["held"] = None in holds or key in holds
        person["relationship"] = relationships.timeline(person["history"])
    from . import contact_links
    contact_links.note_targets(db,people)
    return (people,citations,links) if include_edges else people


def profile(db, key):
    person = dict(contact(db, key))
    history = []
    for row in db.execute("""SELECT id,created,body,data FROM notes JOIN reviews ON note=id
                             WHERE contact=? AND state='accepted' ORDER BY id""", (key,)):
        corrections = [dict(change) for change in db.execute(
            "SELECT * FROM corrections WHERE note=? ORDER BY id", (row["id"],))]
        history.append(_encounter(row, person, corrections))
    evidence = [dict(json.loads(row["data"]), image=row["id"]) for row in db.execute(
        "SELECT id,data FROM images WHERE state='accepted' AND contact=?", (key,))]
    claims = [dict(r) for r in db.execute(
        "SELECT * FROM resolved_claims WHERE contact=? ORDER BY id", (key,))]
    claims.extend(dict(r) for r in db.execute("SELECT * FROM indexed_events WHERE contact=?",(key,)))
    result = dict(person, history=history, images=evidence, claims=claims,
                  relationship=relationships.timeline(history))
    from . import social
    social.suppress(db,{key:result})
    affiliations.attach(db,{key: result},key)
    from . import contact_links
    contact_links.note_targets(db,{key:result})
    return result


def due(db, today=None):
    day = (today or date.today()).isoformat()
    for row in db.execute("""SELECT tasks.id,notes.contact,body,json_extract(data,'$.due') AS deadline
                             FROM tasks JOIN notes ON notes.id=tasks.note
                             JOIN reviews ON reviews.note=notes.id
                             WHERE kind='remind' AND tasks.state='pending'
                             AND reviews.state='accepted' AND deadline<=? ORDER BY deadline""", (day,)):
        yield dict(row)


def finish(db, key):
    with db:
        if not db.execute("UPDATE tasks SET state='done' WHERE id=? AND state='pending'",
                          (key,)).rowcount:
            raise ValueError("No pending task")


def brief(db, key):
    person = profile(db, key)
    points = {}
    for event in person["history"]:
        for field, value in event["facts"].items():
            points[field] = dict(value=value, note=event["id"])
    relationship = person["relationship"]
    if any(k in relationship for k in ("likes", "dislikes", "past_interest")):
        points.pop("interest", None)
        if relationship.get("likes"):
            recent = relationship["likes"][0]
            points["interest"] = dict(value=recent["value"], note=recent["note"])
    result = dict(name=person["name"], topics=points, relationship=relationship)
    if not person["blocked"] and not held(db, key):
        draft = f"Hi {person['name']}, it was great speaking with you."
        if "interest" in points:
            draft += f" How’s {points['interest']['value']} going?"
        if "introduction" in points:
            draft += f" Thanks for offering to introduce me to {points['introduction']['value']['name']}."
        result["preview"] = draft
    return result


def reconnect(db, days, today=None):
    """Use accepted encounter dates as a proxy for last contact."""
    if days < 0:
        raise ValueError("Days must be non-negative")
    today = today or date.today()
    rows = db.execute("""SELECT contacts.id, contacts.name, date(max(created),'localtime') AS latest
                         FROM active_contacts contacts JOIN notes ON notes.contact=contacts.id
                         JOIN reviews ON reviews.note=notes.id
                         WHERE reviews.state='accepted' AND NOT blocked
                         GROUP BY contacts.id ORDER BY latest, contacts.id""")
    for row in rows:
        age = (today - date.fromisoformat(row["latest"])).days
        if age >= days and not held(db, row["id"]):
            topics = brief(db, row["id"])["topics"]
            yield dict(row, days=age, topics=topics)


def introductions(db):
    """Surface offered introductions. A name alone never establishes identity."""
    for row in db.execute("""SELECT contacts.id,contacts.name,notes.id AS source, reviews.data
                             FROM notes JOIN active_contacts contacts ON contacts.id=notes.contact
                             JOIN reviews ON reviews.note=notes.id
                             WHERE reviews.state='accepted' AND NOT blocked
                             ORDER BY notes.id DESC"""):
        offer = json.loads(row["data"]).get("introduction")
        if offer and not held(db, row["id"]):
            yield dict(via=row["name"], contact=row["id"], note=row["source"],
                       offer=offer, candidates=matches(db, offer["name"]))
