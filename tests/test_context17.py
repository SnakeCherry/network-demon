import io
import zipfile
import unittest
from the_networker import linkedin_context, store, mobile


class Context(unittest.TestCase):
    def test_exact_profile_two_way_only(self):
        db=store.connect(':memory:')
        self.addCleanup(db.close)
        db.execute("insert into contacts(name) values('Jo')")
        db.execute("""insert into claims(contact,kind,value,quote,stamp,source,state)
            values(1,'website','https://linkedin.com/in/jo','','','test','accepted')""")
        db.commit()
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as z:
            z.writestr('Invitations.csv','Direction,inviterProfileUrl,inviteeProfileUrl,Sent At\n'
                       'OUTGOING,https://linkedin.com/in/me,https://linkedin.com/in/jo,"11/20/26, 1:22 PM"')
            header='CONVERSATION ID,SENDER PROFILE URL,RECIPIENT PROFILE URLS,DATE,CONTENT\n'
            z.writestr('messages.csv',header+''.join(
                f'{thread},https://linkedin.com/in/{a},https://linkedin.com/in/{b},2026-11-20 12:15:12 UTC,{body}\n'
                for thread,a,b,body in [('a','me','jo','secret robotics Rugby'),('a','jo','me','Rugby'),
                                        ('b','me','jo','Finance'),('c','me','jo','School'),
                                        ('c','jo','other','Travel')]))
        raw=raw.getvalue()
        result=linkedin_context.ingest(db,raw)
        self.assertEqual(result['counts'],dict(invitation=1,exchange=1,discussion=1,shared_topic=1))
        self.assertFalse(mobile.snapshot(db)['people'][0]['entries'])
        linkedin_context.ingest(db,raw,result['confirmation'])
        self.assertEqual(linkedin_context.ingest(db,raw)['counts'],{'repeated':4})
        entries=mobile.snapshot(db)['people'][0]['entries']
        self.assertEqual({e['value'] for e in entries},{'LinkedIn','Sent','Rugby'})
        self.assertNotIn('secret',str(entries))
        self.assertEqual([e['value'] for e in entries if e['kind']=='shared_topic'],['Rugby'])
