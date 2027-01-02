import unittest
from the_networker import conversation_insights as ci
from tests import test_export_import


class Evidence(unittest.TestCase):
    def test_speaker_and_uncertainty(self):
        for text,kind in [('We met at Durham','First meeting'),('We both know Sam','Mutual contact'),
            ('We played tennis','Shared experience'),('I love running','Interest'),
            ('I want to learn German','Ambition'),('I moved to Rome','Personal detail'),
            ('I left Blue Birch','Work'),('I graduated from York','Education'),
            ('We reconnected','Relationship change'),('Can you send the slides?','Request')]:
            self.assertEqual(ci.classify(text,'Contact'),kind)
        for text in ['I love coding','We met at Durham','I work at Blue']:
            self.assertIsNone(ci.classify(text,'You'))
        for text in ['We might meet at Durham','We played tennis?','I love hiking but not now',
                     'I will send my password','He said I love coding']:
            self.assertIsNone(ci.classify(text,'Contact'))
        self.assertEqual(ci.classify('I’ll send the proposal','You'),'Promise')

    def test_linked_sources_only(self):
        from the_networker import export_import
        fixture=test_export_import.ExportImport()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        number='+44 7700 900001'
        extra='[11/10/26, 2:02:00 PM] Me: I will send the slides.\n'
        paths=[fixture.chat('first.zip',number,extra),fixture.chat('second.zip',number,extra+
            f'[11/11/26, 2:00:00 PM] {number}: We met at York.\n'),fixture.chat('pending.zip','Unknown',extra)]
        export_import.ingest(fixture.db,paths)
        data=ci.timeline(fixture.db,1)
        self.assertEqual(data['archives'],2)
        self.assertEqual(data['counts']['Promise'],1)
        self.assertEqual(data['items'][0]['kind'],'First meeting')
        self.assertEqual(data['items'][1]['speaker'],'You')
        self.assertEqual(data['items'][1]['line'],3)

    def test_linkedin_attribution_requires_verified_senders(self):
        import json,hashlib
        from the_networker import linkedin_messages,importer
        fixture=test_export_import.ExportImport()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        data=dict(thread='chat',name='Jo Hall',messages=['I love coding','I love music'],senders=['Jo Hall',''])
        linkedin_messages.import_thread(fixture.db,importer.Index(fixture.db),data)
        path=fixture.root/(hashlib.sha256(b'chat').hexdigest()+'.json')
        path.write_text(json.dumps(data))
        self.assertEqual(ci.timeline(fixture.db,1,fixture.root)['counts'],{'Interest':1})
        data['senders'][1]='Jo Hall'
        path.write_text(json.dumps(data))
        self.assertFalse(ci.timeline(fixture.db,1,fixture.root)['items'])
