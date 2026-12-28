import unittest

from benchmarks.scale import fill
from network_demon import graph, lookup, store


class Snapshot(unittest.TestCase):
    def test_status_and_profile_parity(self):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        fill(db, 55)
        for body, selected in [('Check this', 1), ('Check Person 2', 1), ('Offline', None)]:
            key = store.capture(db, body, selected)
            profiles = store.network_profiles(db)
            for i, person in profiles.items():
                self.assertEqual(lookup._describe(person), lookup.describe(db, i))
                self.assertEqual(person['held'], store.held(db, i))
            store.dismiss_hold(db, key)

    def test_no_per_person_query_or_accepted_note_scan_for_holds(self):
        db = store.connect(':memory:')
        self.addCleanup(db.close)
        fill(db, 30)
        calls = []
        db.create_function('mentions', 2, lambda *args: calls.append(args) or False)
        for query in [lambda: graph.build(db), lambda: lookup.find(db, 'design')]:
            sql = []
            db.set_trace_callback(sql.append)
            query()
            db.set_trace_callback(None)
            self.assertLessEqual(len(sql), 7)
        self.assertFalse(store.unresolved(db, 1))
        self.assertFalse(calls)
