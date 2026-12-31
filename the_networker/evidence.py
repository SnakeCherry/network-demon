"""Transaction-local evidence history. Source keys are ordered JSON PK tuples."""
ORIGINAL = """contacts contact_imports claims friendships merges deleted_contacts
profile_dismissals cleanup_kept notes reviews corrections images tg_inbox
mail_messages mail_recipients import_photos import_photo_links chat_recaps
chat_evidence chat_memories chat_followups chat_topics chat_topic_mentions
chat_topic_history""".split()
UPGRADES = {3: ['pair_status'], 4: ['claim_targets'], 5: ['shared_events','event_members','photo_events']}
TABLES = ORIGINAL + [table for tables in UPGRADES.values() for table in tables]
NOW = "strftime('%Y-%m-%dT%H:%M:%fZ','now')"


def expressions(db, table, prefix=''):
    columns = db.execute(f'PRAGMA table_info({table})').fetchall()
    keys = [prefix+c['name'] for c in sorted(columns,key=lambda c:c['pk']) if c['pk']]
    if not keys:
        raise ValueError(f'Missing evidence key for {table}')
    # Keep binary originals in their existing digest-addressed storage.
    fields = [f"'{c['name']}',{prefix}{c['name']}" for c in columns if c['type']!='BLOB']
    return f"json_array({','.join(keys)})", f"json_object({','.join(fields)})"


def install(db, table):
    key, data = expressions(db, table)
    old, before = expressions(db, table, 'OLD.')
    new, after = expressions(db, table, 'NEW.')
    db.execute(f"""INSERT INTO evidence_versions(origin,locator,payload,baseline)
                   SELECT '{table}',{key},{data},1 FROM {table}""")
    for event in ('INSERT','UPDATE','DELETE'):
        guard = f'WHEN {before} IS NOT {after}' if event=='UPDATE' else ''
        # Also retire a replaced key when SQLite suppresses REPLACE delete triggers.
        keys = {'INSERT':new, 'DELETE':old, 'UPDATE':old+','+new}[event]
        append = '' if event=='DELETE' else f"""
            INSERT INTO evidence_versions(origin,locator,payload)
            VALUES ('{table}',{new},{after});"""
        db.execute(f"""CREATE TRIGGER journal_{table}_{event} AFTER {event} ON {table}
            {guard} BEGIN
            UPDATE evidence_versions SET retired_at={NOW}
            WHERE origin='{table}' AND locator IN ({keys}) AND retired_at IS NULL;
            {append}
            END""")


def audit(db):
    """Compare the complete projection in both directions, including content."""
    counts = {}
    for table in TABLES:
        key, data = expressions(db, table)
        count = db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        actual = db.execute('SELECT count(*) FROM current_evidence WHERE origin=?',(table,)).fetchone()[0]
        if count != actual or db.execute(f"""SELECT {key},{data} FROM {table}
                EXCEPT SELECT locator,payload FROM current_evidence WHERE origin=? LIMIT 1""",
                (table,)).fetchone():
            raise ValueError(f'Evidence mismatch for {table}')
        counts[table] = count
    return counts


def migrate(db):
    with db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE IF NOT EXISTS evidence_schema(version INTEGER PRIMARY KEY)')
        version = db.execute('SELECT max(version) FROM evidence_schema').fetchone()[0]
        changed = version != max(UPGRADES)
        if version is None:
            db.execute(f"""CREATE TABLE evidence_versions(
                id INTEGER PRIMARY KEY AUTOINCREMENT, origin TEXT NOT NULL,
                locator TEXT NOT NULL, payload TEXT NOT NULL CHECK(json_valid(payload)),
                recorded_at TEXT NOT NULL DEFAULT ({NOW}), retired_at TEXT,
                baseline INTEGER NOT NULL DEFAULT 0)""")
            db.execute("""CREATE UNIQUE INDEX evidence_live ON evidence_versions(origin,locator)
                          WHERE retired_at IS NULL""")
            db.execute('CREATE VIEW current_evidence AS SELECT * FROM evidence_versions WHERE retired_at IS NULL')
            for table in ORIGINAL:
                install(db,table)
            db.execute('INSERT INTO evidence_schema VALUES(1)')
            version = 1
        if version == 1:
            from . import temporal_graph
            db.execute(temporal_graph.SCHEMA)
            db.execute("INSERT INTO evidence_schema VALUES(2)")
            version = 2
        if not 2 <= version <= max(UPGRADES):
            raise ValueError('Unsupported evidence schema')
        for target,tables in UPGRADES.items():
            if version < target:
                for table in tables:
                    install(db,table)
                db.execute('INSERT INTO evidence_schema VALUES(?)',(target,))
        if changed:
            audit(db)
