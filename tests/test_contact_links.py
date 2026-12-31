from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from the_networker import (chat_people, contact_links, evidence, friendships, graph, identity,
                           insights, lookup, mobile, social, store, workspace)


class ContactLinks(TestCase):
    def setUp(self):
        db=self.db=store.connect(':memory:')
        self.addCleanup(db.close)
        with db:
            db.execute("INSERT INTO contacts(name) VALUES ('Sam West'), ('Jo Hall'), ('Jo Lee')")

    def save(self,target=None):
        insights.remember(self.db,1,dict(person='Sam West',value='Jo Hall',kind='connection',target=target))

    def targets(self):
        return [(e['target'],e['value']) for e in mobile.snapshot(self.db)['people'][0]['entries']
                if e.get('target') and not e.get('weight')]

    def test_rename_namesake_restore_merge(self):
        self.save()
        identity.edit_contact(self.db,'rename-contact',2,'Jo Hall','Jo Lake')
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall')")
        self.assertEqual(self.targets(),[(2,'Jo Lake')])
        self.assertEqual(lookup.describe(self.db,1)['entries'][0]['quote'],'Jo Hall')
        self.assertEqual(graph.build(self.db)['edges'][0]['target'],'2')
        identity.edit_contact(self.db,'delete-contact',2,'Jo Lake')
        self.assertFalse(self.targets())
        self.assertFalse(graph.build(self.db)['edges'])
        identity.edit_contact(self.db,'restore-contact',2,'Jo Lake')
        self.assertEqual(self.targets(),[(2,'Jo Lake')])
        identity.merge(self.db,3,2)
        self.assertEqual(self.targets(),[(3,'Jo Lee')])
        self.assertEqual(evidence.audit(self.db)['claim_targets'],1)
        identity.merge(self.db,1,3)
        self.assertFalse(self.targets())

    def test_duplicate_name_needs_selection(self):
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall')")
        with self.assertRaises(ValueError):
            self.save()
        self.save(4)
        self.assertEqual(self.targets(),[(4,'Jo Hall')])
        self.assertEqual(graph.build(self.db)['edges'][0]['target'],'4')
        with self.assertRaises(ValueError):
            self.save(3)

    def legacy(self):
        with self.db:
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,state,stamp)
             VALUES(1,'connection','Jo Hall','Jo Hall','prior','accepted','')""")

    def test_migrate_using_historical_identity_only(self):
        self.legacy()
        identity.edit_contact(self.db,'rename-contact',2,'Jo Hall','Jo Lake')
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall')")
            contact_links.migrate(self.db)
            contact_links.migrate(self.db)
        self.assertEqual(self.targets(),[(2,'Jo Lake')])

    def test_ambiguous_claim_does_not_rebind_when_one_namesake_goes(self):
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES ('Jo Hall')")
        self.legacy()
        identity.edit_contact(self.db,'delete-contact',4,'Jo Hall')
        with self.db:
            contact_links.migrate(self.db)
        self.assertFalse(graph.build(self.db)['edges'])
        self.assertFalse(self.targets())
        contact_links.confirm(self.db,1,1,2,'Jo Hall')
        self.assertEqual(self.targets(),[(2,'Jo Hall')])
        with self.assertRaises(ValueError):
            contact_links.confirm(self.db,1,1,3,'Jo Lee')

    @patch('the_networker.chat_people.owner',return_value=('Sam West',{'sam','sam west'}))
    def test_manual_level_overrides_owner_claim(self,_):
        with self.db:
            self.db.execute("""INSERT INTO claims(contact,kind,value,quote,source,state,stamp)
                VALUES(2,'relationship','Close friend','earlier','prior','accepted','')""")
        query=lambda:friendships.query(self.db,"Who are Sam West's close friends?")
        self.assertIn('Jo Hall',query())
        friendships.set_link(self.db,1,2,'Acquaintances')
        self.assertNotIn('Jo Hall',query())
        self.assertNotIn('Close friend',str(lookup.describe(self.db,2)))
        friendships.set_link(self.db,1,2,social.ENDED)
        friendships.set_link(self.db,1,2,'Friends')
        self.assertNotIn('Jo Hall',query())
        self.assertIn('Jo Hall',friendships.query(self.db,"Who are Sam West's friends?"))
