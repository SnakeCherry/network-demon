import unittest
from the_networker.contact_files import cards, spreadsheet


class Readers(unittest.TestCase):
    def test_samsung(self):
        raw = b"""BEGIN:VCARD
VERSION:2.1
N;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:Lee;Ren=C3=
=A9;;;
TEL;CELL:00 44 (123) 456-789
PHOTO;ENCODING=BASE64:AAAA
 BBBB
END:VCARD"""
        self.assertEqual(list(cards(raw))[0][1],dict(name='René Lee',facts=[('phone','+44123456789')]))

    def test_apple(self):
        raw = b'BEGIN:VCARD\r\nFN:Jo Hall\r\nitem1.EMAIL:JO@EXAM\r\n PLE.COM\r\nORG:Oak\\; Tree;Ops\r\nEND:VCARD'
        self.assertEqual(list(cards(raw))[0][1]['facts'],[('affiliation','Oak; Tree'),('email','jo@example.com')])

    def test_linkedin(self):
        text = 'Notes:\nA preamble, here\nFirst Name,Last Name,Company,Connected On\nJo,Hall,"Oak, Inc",3 May 2020'
        self.assertEqual(list(spreadsheet(text,'linkedin'))[0][1]['facts'],
                         [('affiliation','Oak, Inc'),('connected_on','3 May 2020')])

    def test_google(self):
        for names in ('First Name,Last Name','Given Name,Family Name'):
            text = names+',E-mail 1 - Value,Phone 2 - Value,Organization 1 - Title\nA,B,a@b ::: c@d,123,CEO'
            row = list(spreadsheet(text,'google'))[0][1]
            self.assertEqual((row['name'],len(row['facts'])),('A B',4))

    def test_invalid(self):
        self.assertIsNone(list(cards(b'BEGIN:VCARD\nTEL:123\nEND:VCARD'))[0][1])
        with self.assertRaises(ValueError):
            list(cards(b'BEGIN:VCARD\nFN:Jo'))
