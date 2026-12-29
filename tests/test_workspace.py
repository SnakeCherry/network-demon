import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from network_demon import workspace, phone_link, import_review, store
from benchmarks.batch7 import save


class Workspace(unittest.TestCase):
    def setUp(self):
        self.db=store.connect(':memory:')
        self.addCleanup(self.db.close)

    def test_preview_is_bound_to_contents(self):
        card=b'BEGIN:VCARD\nFN:Jo Hall\nEND:VCARD'
        preview=workspace.upload(self.db,card,'apple')
        self.assertEqual(store.network_profiles(self.db),{})
        with self.assertRaises(ValueError):
            workspace.upload(self.db,card.replace(b'Jo',b'Mae'),'apple',preview['confirmation'])
        result=workspace.upload(self.db,card,'apple',preview['confirmation'])
        self.assertEqual(result['people'],1)
        with self.assertRaises(ValueError):
            workspace.upload(self.db,card,'apple',preview['confirmation'])

    def test_origin_keys(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'ledger'
            desktop=workspace.prefix(path,'desktop')
            self.assertEqual(desktop,workspace.prefix(path,'desktop'))
            self.assertNotEqual(desktop,workspace.prefix(path,'phone'))
            self.assertNotEqual(desktop,workspace.prefix(Path(d)/'other','desktop'))

    def test_profile_edit(self):
        save(self.db,'Jo likes jazz.','Jo',interest='jazz')
        state=import_review.snapshot(self.db)
        fact=import_review.insights.report(self.db,1)[0]['facts'][0]
        request=dict(action='edit-evidence',reference=fact,id=1,replacement='chess',version=state['version'])
        import_review.decide(self.db,request)
        self.assertEqual(store.profile(self.db,1)['relationship']['likes'][0]['value'],'chess')
        with self.assertRaises(ValueError):
            import_review.decide(self.db,request)

    def test_phone_controls(self):
        with self.assertRaises(ValueError):
            workspace.action(SimpleNamespace(db=self.db,desktop=False),dict(action='phone-on'))
        with patch.object(phone_link,'config',return_value={'BackendState':'Stopped'}),patch.object(phone_link.subprocess,'Popen') as launch:
            with self.assertRaisesRegex(ValueError,'Connect Tailscale'):
                phone_link.PhoneLink().start(None)
            launch.assert_not_called()

    def test_existing_service(self):
        status={'BackendState':'Running','Self':{'DNSName':'example.private.ts.net.'}}
        with patch.object(phone_link,'config',side_effect=[status,{'Web':{'host:9443':{}}}]):
            with self.assertRaisesRegex(ValueError,'in use'):
                phone_link.PhoneLink().start(None)
