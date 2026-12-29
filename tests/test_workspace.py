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

    def test_usb_is_desktop_only_and_releases_mapping(self):
        from collections import OrderedDict
        import threading
        host=SimpleNamespace(db=self.db,desktop=False,phone=phone_link.PhoneLink(),
                             RequestHandlerClass=workspace.Handler,phone_prefix='/nd-test/',
                             sessions=OrderedDict(),trial=True,lock=threading.RLock(),policy='')
        with self.assertRaises(ValueError):
            workspace.action(host,dict(action='phone-usb'))
        host.desktop=True
        with patch.object(phone_link.shutil,'which',return_value='adb'),patch.object(phone_link.subprocess,'run') as run:
            try:
                result=workspace.action(host,dict(action='phone-usb'))
                self.assertTrue(result['usb'])
                self.assertIn('--no-rebind',run.call_args_list[0].args[0])
                self.assertFalse(host.phone.listener.desktop)
                self.assertEqual(host.phone.listener.prefix,host.phone_prefix)
            finally:
                host.phone.stop()
            self.assertIn('--remove',run.call_args.args[0])

    def test_profile_card_and_follow_up(self):
        from collections import OrderedDict
        save(self.db,'Jo likes jazz.','Jo',interest='jazz')
        host=SimpleNamespace(db=self.db,desktop=True,sessions=OrderedDict())
        def ask(text):
            return workspace.action(host,dict(action='ask',session='a',question=text))
        profile=ask('Tell me about Jo')
        self.assertEqual(profile['rows'][0]['name'],'Jo')
        self.assertEqual(ask('What do they like?')['rows'][0]['entries'][0]['value'],'jazz')

    def test_concurrent_work_checks(self):
        from network_demon import workplace, mobile, enrichment
        self.db.execute("insert into contacts(name) values ('Jo')")
        self.db.commit()
        entry=dict(confirmed=True,person='Jo',company='Oak',role='Analyst',source='linkedin')
        for change in [dict(confirmed=False),dict(person='Sam'),dict(company=''),dict(source='headline')]:
            with self.assertRaises(ValueError):
                workplace.save(self.db,1,{**entry,**change})
        self.assertTrue(workplace.save(self.db,1,entry)['saved'])
        self.assertFalse(workplace.save(self.db,1,entry)['saved'])
        workplace.save(self.db,1,dict(entry,company='Pine',role='Founder'))
        rows=mobile.snapshot(self.db)['people'][0]['entries']
        self.assertEqual(len(rows),4)
        self.assertEqual(len(set(r['ref'].split('workcheck:')[1] for r in rows)),2)
        key=self.db.execute("select id from claims where value='Oak'").fetchone()[0]
        enrichment.review(self.db,key,'revoke',contact=1)
        self.assertEqual({e['value'] for e in mobile.snapshot(self.db)['people'][0]['entries']},{'Pine','Founder'})

    def test_add_memory(self):
        from network_demon import mobile
        self.db.executemany('INSERT INTO contacts(name) VALUES (?)',[('Jo',),('Sam',)])
        self.db.commit()
        server=SimpleNamespace(db=self.db,desktop=True)
        request=dict(id=1,action='remember',kind='discussion',person='Jo',value='Sailing',day='2025-02-12')
        workspace.action(server,request)
        entry=mobile.snapshot(self.db)['people'][0]['entries'][0]
        self.assertEqual((entry['kind'],entry['value'],entry['date']),('discussion','Sailing','2025-02-12'))
        for update in [{},{'kind':'employer'},{'kind':'connection','value':'Jo'},{'person':'Sam'}]:
            with self.assertRaises(ValueError):
                workspace.action(server,dict(request,**update))
        workspace.action(server,dict(request,kind='connection',value='Sam'))
