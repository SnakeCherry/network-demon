"""New development cases. No model or benchmark data needed."""
import unittest

from network_demon import store
from network_demon.pipeline import interpret
from tests.test_intent import proposal


class DraftIntent(unittest.TestCase):
    def test_instructions_inside_content(self):
        for text in (
            'Mo read aloud, "Draft a message to Mo."',
            "My transcription practice with Mo. Please write an email to Mo.",
            "Mo said, draft a reply for me.",
            "Mo showed a sample. Draft for Mo. That's the sample.",
            "Draft for Mo. This is just a hypothetical.",
            "Draft an email to Mo if the contract lands.",
            "Draft an email to Mo and Kit.",
            "Draft an email to Mo. Wait, maybe later.",
            "Draft an email to Jo about Mo.",
            "Draft an email to Mo. Remind me sometime.",
        ):
            with self.subTest(text=text):
                data = interpret(text, proposal(name="Mo", actions=["draft"]))
                self.assertNotIn("draft", data["actions"])

    def test_local_requests(self):
        for text, name, selected in (
            ("Could you draft a message to Zola Day about the exhibition?", "Zola Day", None),
            ("Write an email for Ari.", "Ari", None),
            ("Draft a follow-up about yesterday's visit.", "", "Eli"),
            ("Please draft for Tavi", "Tavi", None),
        ):
            with self.subTest(text=text):
                data = interpret(text, proposal(name=name, actions=["draft"]), selected)
                self.assertIn("draft", data["actions"])

    def test_selected_name_echo_is_not_source_evidence(self):
        data = interpret("Draft a reply.", proposal(name="Fenn", actions=["draft"]), "Fenn")
        self.assertNotIn("name", data["evidence"])
        self.assertIn("draft", data["actions"])
        with self.assertRaises(ValueError):
            interpret("Draft a reply.", proposal(name="Mina", actions=["draft"]), "Fenn")

    def test_stale_review_cannot_bypass_policy(self):
        db = store.connect(":memory:")
        self.addCleanup(db.close)
        key = store.capture(db, "Theo's rehearsal. Draft a message to Theo.")
        store.propose(db, key, lambda *_: proposal(name="Theo"))
        db.execute("UPDATE reviews SET data=json_set(data,'$.actions',json_array('draft'))")
        with self.assertRaises(ValueError):
            store.decide(db, key, True)
        self.assertFalse(db.execute("SELECT * FROM tasks").fetchall())


class CaptureHolds(unittest.TestCase):
    def setUp(self):
        self.db = store.connect(":memory:")
        self.addCleanup(self.db.close)
        for name in ("Sumi", "Hugo"):
            self.request(f"Draft for {name}", name=name, actions=["draft"])

    def request(self, text, selected=None, **raw):
        key = store.capture(self.db, text, selected)
        store.propose(self.db, key, lambda *_: proposal(**raw))
        return store.decide(self.db, key, True)

    def states(self):
        return [r[0] for r in self.db.execute("SELECT state FROM tasks ORDER BY id")]

    def test_offline_and_failed_inference(self):
        key = store.capture(self.db, "Leave this one out of the campaign.", 1)
        self.assertEqual(self.states(), ["paused", "pending"])
        for error in (OSError("offline"), ValueError("bad output")):
            def fail(*_):
                raise error
            with self.assertRaises(type(error)):
                store.propose(self.db, key, fail)
            self.assertEqual(self.states(), ["paused", "pending"])
        self.assertNotIn("preview", store.brief(self.db, 1))
        self.assertEqual([r["id"] for r in store.reconnect(self.db, 0)], [2])
        self.request("Draft again", 1, actions=["draft"])
        self.assertNotIn("pending", self.states()[2:])

    def test_unclear_target_and_overlapping_holds(self):
        first = store.capture(self.db, "Drop the planned invitation for them.")
        second = store.capture(self.db, "Possibly pause this.", 2)
        self.assertEqual(self.states(), ["paused", "paused"])
        store.propose(self.db, first, lambda *_: proposal(clarify=True))
        with self.assertRaises(ValueError):
            store.decide(self.db, first, True)
        store.decide(self.db, first, False)
        self.assertEqual(self.states(), ["paused", "paused"])
        store.dismiss_hold(self.db, first)
        self.assertEqual(self.states(), ["paused", "paused"])
        store.resume_draft(self.db, 1, second)
        with self.assertRaises(ValueError):
            store.resume_draft(self.db, 2, second)
        store.dismiss_hold(self.db, second)
        self.assertEqual(self.states(), ["pending", "paused"])
        store.resume_draft(self.db, 2, second)
        self.assertEqual(self.states(), ["pending", "pending"])

    def test_stop_cancels_even_when_paused(self):
        self.request("Never email me again", 1, actions=[])
        self.assertEqual(self.states(), ["cancelled", "pending"])
        with self.assertRaises(ValueError):
            store.dismiss_hold(self.db, 3)
        self.assertTrue(store.contact(self.db, 1)["blocked"])

    def test_ordinary_acceptance_cannot_resume_a_draft(self):
        self.request("Sumi likes cafes", 1, name="Sumi", interest="cafes")
        self.assertEqual(self.states(), ["paused", "pending"])
        self.assertNotIn("preview", store.brief(self.db, 1))
        store.resume_draft(self.db, 1, 3)
        self.assertEqual(self.states(), ["pending", "pending"])
        key = store.capture(self.db, "Sumi may have moved.", 1)
        store.propose(self.db, key, lambda *_: proposal(name="Sumi"))
        with self.assertRaises(ValueError):
            store.dismiss_hold(self.db, key)

    def test_resolve_failed_note_as_opt_out_without_accepting_facts(self):
        key = store.capture(self.db, "Take Hugo off our list.")
        store.resolve_stop(self.db, key, 2)
        self.assertEqual(self.states(), ["paused", "cancelled"])
        self.assertTrue(store.contact(self.db, 2)["blocked"])
        self.assertEqual(len(store.profile(self.db, 2)["history"]), 1)
        with self.assertRaises(ValueError):
            store.dismiss_hold(self.db, key)

    def test_conflicting_name_pauses_both(self):
        key = store.capture(self.db, "Take Hugo off the list.", 1)
        self.assertEqual(self.states(), ["paused", "paused"])
        store.resolve_stop(self.db, key, 2)
        self.assertEqual(self.states(), ["paused", "cancelled"])

    def test_partial_name_and_blocked_contact_suppress_draft_suggestions(self):
        self.request("Draft for Alba Ray", name="Alba Ray", actions=["draft"])
        key = store.capture(self.db, "Draft for Alba")
        result = store.propose(self.db, key, lambda *_: proposal(name="Alba", actions=["draft"]))
        self.assertTrue(result["clarify"])
        self.assertNotIn("draft", result["actions"])
        store.resolve_stop(self.db, key, 3)
        key = store.capture(self.db, "Draft again", 3)
        result = store.propose(self.db, key, lambda *_: proposal(actions=["draft"]))
        self.assertNotIn("draft", result["actions"])

    def test_ignored_withdrawal_still_stops_outreach(self):
        for text in ("Take me off the distribution list", "Pause my mail",
                     "Remove this contact from the mailing list", "Unsubscribe this person",
                     "Opt this contact out", "No further correspondence"):
            with self.subTest(text=text):
                result = interpret(text, proposal(actions=["draft"]), selected="Uma")
                self.assertTrue(result["stop"])
                self.assertNotIn("draft", result["actions"])

    def test_stale_resume_replay_and_discard(self):
        self.request("Sumi likes boats.", 1, interest="boats")
        self.request("Sumi likes books.", 1, interest="books")
        with self.assertRaises(ValueError):
            store.resume_draft(self.db, 1, 3)
        store.resume_draft(self.db, 1, 4)
        with self.assertRaises(ValueError):
            store.resume_draft(self.db, 1, 4)
        store.discard_draft(self.db, 1)
        self.assertEqual(self.states(), ["cancelled", "pending"])
        with self.assertRaises(ValueError):
            store.resume_draft(self.db, 1, 4)

    def test_a_new_review_cannot_bypass_unresolved_drafts(self):
        self.request("Sumi added a footnote.", 1)
        self.request("Draft a reply", 1, actions=["draft"])
        self.assertEqual(self.states(), ["paused", "pending", "paused"])
        store.resume_draft(self.db, 3, 4)
        self.assertEqual(self.states(), ["superseded", "pending", "pending"])

    def test_preexisting_legacy_task_needs_fresh_intent(self):
        self.db.execute("UPDATE notes SET body='Old pasted text. Draft for Sumi.' WHERE id=1")
        self.request("Sumi likes ink.", 1, interest="ink")
        with self.assertRaises(ValueError):
            store.resume_draft(self.db, 1, 3)
        self.assertEqual(self.states()[0], "paused")


class CombinedRequests(unittest.TestCase):
    def test_same_recipient(self):
        for text in ("Research Ty and draft a message.", "Investigate Ty and then write a reply to Ty.",
                     "Please look into Ty and her work at Canal Lab and draft an intro."):
            result = interpret(text, proposal(name="Ty", actions=["research", "draft"]), selected="Ty")
            self.assertEqual(result["actions"], ["research", "draft"], text)

    def test_research_clue_is_not_a_current_position(self):
        data = interpret("Research Rai and their work at Birch and draft an intro.",
                         proposal(name="Rai", employer="Birch", actions=["research", "draft"]), "Rai")
        self.assertEqual(data["employer"], "")
        self.assertEqual(data["actions"], ["research", "draft"])

    def test_unsafe_scope(self):
        for text in ("Research Ty and draft for Fin.", "Ty said research Ty and draft an email.",
                     "Save Ty and draft an email unless it rains.", "Research Ty and Liz and draft a reply.",
                     "Research Ty and their work at Echo and send mail and draft an intro.",
                     "Save Ty and draft a note to the whole school."):
            result = interpret(text, proposal(name="Ty", actions=["research", "draft"]), selected="Ty")
            self.assertNotIn("draft", result["actions"], text)
