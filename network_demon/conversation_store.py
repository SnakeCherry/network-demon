"""Relational WhatsApp history. An import receipt owns the identity decision."""
import json

SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_recaps(
    receipt INTEGER PRIMARY KEY REFERENCES contact_imports ON DELETE CASCADE,
    incoming INTEGER CHECK(incoming>=0), outgoing INTEGER CHECK(outgoing>=0));
CREATE TABLE IF NOT EXISTS chat_evidence(
    id INTEGER PRIMARY KEY,
    receipt INTEGER NOT NULL REFERENCES contact_imports ON DELETE CASCADE,
    day TEXT NOT NULL, line INTEGER NOT NULL CHECK(line>0),
    UNIQUE(receipt,day,line));
CREATE TABLE IF NOT EXISTS chat_memories(
    id INTEGER PRIMARY KEY,
    evidence INTEGER NOT NULL REFERENCES chat_evidence ON DELETE CASCADE,
    summary TEXT NOT NULL, UNIQUE(evidence,summary));
CREATE TABLE IF NOT EXISTS chat_followups(
    memory INTEGER PRIMARY KEY REFERENCES chat_memories ON DELETE CASCADE,
    question TEXT NOT NULL CHECK(length(question)>0));
CREATE TABLE IF NOT EXISTS chat_topics(
    id INTEGER PRIMARY KEY, label TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS chat_topic_mentions(
    evidence INTEGER NOT NULL REFERENCES chat_evidence ON DELETE CASCADE,
    topic INTEGER NOT NULL REFERENCES chat_topics,
    kind TEXT NOT NULL, import_state TEXT NOT NULL,
    PRIMARY KEY(evidence,topic,kind));
CREATE INDEX IF NOT EXISTS chat_topic_lookup ON chat_topic_mentions(topic,evidence);
CREATE TABLE IF NOT EXISTS chat_topic_history(
    receipt INTEGER NOT NULL REFERENCES contact_imports ON DELETE CASCADE,
    topic INTEGER NOT NULL REFERENCES chat_topics,
    first_day TEXT NOT NULL, last_day TEXT NOT NULL, days INTEGER NOT NULL,
    PRIMARY KEY(receipt,topic));
CREATE INDEX IF NOT EXISTS chat_contact_lookup ON contact_imports(contact,source,state);
CREATE VIEW IF NOT EXISTS contact_memories AS
    SELECT r.contact,m.id,m.summary,f.question,e.receipt,e.day,e.line
    FROM contact_imports r JOIN chat_evidence e ON e.receipt=r.id
    JOIN chat_memories m ON m.evidence=e.id LEFT JOIN chat_followups f ON f.memory=m.id
    WHERE r.source='whatsapp' AND r.state='attached' AND r.contact IN (SELECT id FROM active_contacts);
"""


def evidence(db, receipt, day, line):
    args=(receipt,day,line)
    db.execute('INSERT INTO chat_evidence(receipt,day,line) VALUES (?,?,?) ON CONFLICT DO NOTHING',args)
    return db.execute('SELECT id FROM chat_evidence WHERE receipt=? AND day=? AND line=?',args).fetchone()[0]


def save(db, receipt, recap):
    """Inside the import transaction. Never replace a previously saved recap."""
    if not db.execute('INSERT INTO chat_recaps VALUES (?,?,?) ON CONFLICT(receipt) DO NOTHING',
                      (receipt,recap.get('incoming'),recap.get('outgoing'))).rowcount:
        return False
    for item in recap['memories']:
        ref=evidence(db,receipt,item['day'],item['line'])
        key=db.execute('INSERT INTO chat_memories(evidence,summary) VALUES (?,?)',
                       (ref,item['summary'])).lastrowid
        if item.get('question'):
            db.execute('INSERT INTO chat_followups VALUES (?,?)',(key,item['question']))
    return True


def topic(db,label):
    db.execute('INSERT INTO chat_topics(label) VALUES (?) ON CONFLICT DO NOTHING',(label,))
    return db.execute('SELECT id FROM chat_topics WHERE label=?',(label,)).fetchone()[0]


def index_topics(db,receipt,item):
    # Preserve original observations for replay and the identity review queue.
    db.execute('DELETE FROM chat_topic_mentions WHERE evidence IN (SELECT id FROM chat_evidence WHERE receipt=?)',(receipt,))
    db.execute('DELETE FROM chat_topic_history WHERE receipt=?',(receipt,))
    for kind,label,day,line,state in item.get('observations',[]):
        if kind in ('discussion','shared_topic','recurring'):
            db.execute('INSERT INTO chat_topic_mentions VALUES (?,?,?,?)',
                       (evidence(db,receipt,day,line),topic(db,label),kind,state))
    for label,stats in (item.get('activity') or {}).get('topics',{}).items():
        db.execute('INSERT INTO chat_topic_history VALUES (?,?,?,?,?)',
                   (receipt,topic(db,label),stats['first'],stats['last'],stats['days']))


def migrate(db):
    db.executescript(SCHEMA)
    with db:
        db.execute('BEGIN IMMEDIATE')
        upgrade=db.execute('PRAGMA user_version').fetchone()[0]<2
        rows=db.execute("""SELECT id,data FROM contact_imports WHERE source='whatsapp'
            AND (? OR json_type(data,'$.recap')='object')""",(upgrade,)).fetchall()
        for receipt,raw in rows:
            item=json.loads(raw)
            index_topics(db,receipt,item)
            if item.get('recap') is not None:
                if not save(db,receipt,item['recap']):
                    raise ValueError('Conflicting legacy and relational WhatsApp summaries')
                db.execute("UPDATE contact_imports SET data=json_remove(data,'$.recap') WHERE id=?",(receipt,))
        if upgrade:
            db.execute('PRAGMA user_version=2')
