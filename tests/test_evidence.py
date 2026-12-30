import unittest
from unittest.mock import patch
from network_demon import store, evidence


class Journal(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(':memory:')
        self.addCleanup(self.db.close)

    def test_history_and_rollback(self):
        db = self.db
        db.execute("INSERT INTO contacts(name) VALUES ('Sam')")
        db.commit()
        db.execute("UPDATE contacts SET name='Jo'")
        db.rollback()
        db.execute("UPDATE contacts SET name=name")
        db.execute("UPDATE contacts SET name='Lee'")
        db.execute("DELETE FROM contacts")
        self.assertEqual([tuple(r) for r in db.execute("""
            SELECT payload->>'name',retired_at IS NOT NULL FROM evidence_versions ORDER BY id""")],
            [('Sam',1),('Lee',1)])
        self.assertEqual(evidence.audit(db)['contacts'],0)

    def test_atomic_upgrade(self):
        with patch.object(evidence,'migrate'):
            db = store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("INSERT INTO contacts(name) VALUES ('Jo')")
        db.commit()
        with patch.object(evidence,'audit',side_effect=ValueError):
            self.assertRaises(ValueError,evidence.migrate,db)
        self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='evidence_versions'").fetchone())
        evidence.migrate(db)
        evidence.migrate(db)
        self.assertEqual(db.execute('SELECT sum(baseline) FROM evidence_versions').fetchone()[0],1)
        self.assertEqual(evidence.audit(db)['contacts'],1)
