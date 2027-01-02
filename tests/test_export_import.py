import tempfile
import unittest
import zipfile
from pathlib import Path
from the_networker import export_import,store,originals


class ExportImport(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=store.connect(self.root/'test.db')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO contacts(name) VALUES('Jo Hall')")
            self.db.execute("INSERT INTO claims(contact,kind,value,quote,stamp,source,state) VALUES(1,'phone','+447700900001','','test','','accepted')")

    def chat(self,name,title,extra=''):
        path=self.root/name
        with zipfile.ZipFile(path,'w') as archive:
            archive.writestr('chat.md','# WhatsApp Chat Export: '+title+'\n'+name)
            archive.writestr('chat.txt',f'[11/10/26, 2:00:00 PM] Me: Hello\n[11/10/26, 2:01:00 PM] {title}: I like tennis.\n'+extra)
        return path

    def test_mixed_batch_and_replay(self):
        phone='+44 7700 900001'
        bad=self.root/'bad.zip'
        bad.write_bytes(b'incomplete')
        paths=[bad,self.chat('a.zip',phone),self.chat('b.zip',phone),self.chat('c.zip','Jo'),
               self.chat('d.zip','Group','[11/10/26, 2:02:00 PM] Third: Hi')]
        result=export_import.ingest(self.db,paths)
        self.assertEqual(result,dict(failed=1,linked=1,duplicates=1,pending=1,groups=1))
        self.assertEqual(export_import.ingest(self.db,paths[1:]),dict(duplicates=3,groups=1))
        self.assertEqual(self.db.execute('SELECT count(*) FROM contact_imports').fetchone()[0],2)
        self.assertEqual(len(list(originals.folder(self.db).glob('*.zip'))),2)
        self.assertTrue(list(originals.messages(self.db,[1])))

    def test_profile_defaults_and_remembered_selection(self):
        from unittest.mock import patch
        from the_networker import export_browser
        paths=[self.root/'Profiles'/name for name in ('z.default-release','a.Work')]
        for path in paths:
            path.mkdir(parents=True)
            (path/'prefs.js').touch()
        (self.root/'installs.ini').write_text('[install]\nDefault=Profiles/z.default-release\n')
        self.assertEqual(export_browser.profiles(self.root),paths)
        with patch.object(export_browser,'profiles',return_value=paths),patch('builtins.input',side_effect=['2','']),patch('builtins.print'):
            self.assertEqual(export_browser.choose(self.root),paths[1])
            self.assertEqual(export_browser.choose(self.root),paths[1])

    def test_updates_download_and_retention(self):
        from the_networker.firefox_export import save_download
        phone='+44 7700 900001'
        first=save_download(self.chat('a.zip',phone),self.root,'chat')
        self.assertEqual(export_import.ingest(self.db,[first])['linked'],1)
        newer=save_download(self.chat('b.zip',phone,f'[11/11/26, 2:03:00 PM] {phone}: I like cooking.\n'),self.root,'chat')
        self.assertNotEqual(first,newer)
        self.assertEqual(export_import.ingest(self.db,[newer])['linked'],1)
        self.assertEqual(self.db.execute("SELECT json_extract(data,'$.processed_after') FROM contact_imports ORDER BY id DESC LIMIT 1").fetchone()[0],2)
        self.assertTrue(self.db.execute("SELECT 1 FROM claims WHERE contact=1 AND value='cooking'").fetchone())
        self.assertEqual(export_import.ingest(self.db,[newer])['duplicates'],1)
        self.assertEqual(export_import.check_storage([first,newer],self.root/'test.db'),2)
        self.assertEqual(export_import.check_storage([first],self.root/'other.db'),0)

    def test_repackaged_download_has_verified_transcript(self):
        first=self.chat('first.zip','Jo')
        export_import.ingest(self.db,[first])
        changed_zip=self.chat('repacked.zip','Jo')
        self.assertNotEqual(first.read_bytes(),changed_zip.read_bytes())
        self.assertEqual(export_import.check_storage([changed_zip],self.root/'test.db'),1)
        different=self.chat('changed.zip','Jo','[11/12/26, 2:00:00 PM] Jo: New text')
        self.assertEqual(export_import.check_storage([different],self.root/'test.db'),0)

    def test_group_title_is_not_a_sender(self):
        path=self.root/'team.zip'
        with zipfile.ZipFile(path,'w') as archive:
            archive.writestr('chat.md','# WhatsApp Chat Export: Jo Hall')
            archive.writestr('chat.txt','[11/10/26, 2:00:00 PM] Me: Hi\n[11/10/26, 2:01:00 PM] Pat: Hi')
        self.assertEqual(export_import.ingest(self.db,[path]),dict(groups=1))
        self.assertTrue(path.exists())
        self.assertFalse(self.db.execute('SELECT * FROM whatsapp_archives').fetchall())
        self.assertFalse(self.db.execute('SELECT * FROM contact_imports').fetchall())

    def test_community_system_notice_but_not_direct_message(self):
        notice='This group is part of a community.'
        for prefix,expected in [('',True),('Jo: ',False)]:
            path=self.chat('community.zip','Jo','[11/10/26, 2:02:00 PM] '+prefix+notice)
            self.assertEqual(export_import.group_archive(path.read_bytes()),expected)
