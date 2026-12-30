"""Local mail text is separate from profile claims and never part of phone snapshots."""
import re
from .mail_analysis import Plain, sender_matches

BOUNDARY=re.compile(r'(?im)^[ \t]*(?:>|from:|on [^\n]{1,400} wrote:|[-_]{4,} *(?:original message|forwarded message)?|begin forwarded message:|_{4,})')
FORWARD=re.compile(r'(?i)^(?:re:\s*)*fw(?:d)?:')


class MailText(Plain):
    def handle_starttag(self,tag,attrs):
        if tag=='blockquote':
            self.parts.append('\n> ')
        else:
            super().handle_starttag(tag,attrs)

    def handle_endtag(self,tag):
        if tag!='blockquote':
            super().handle_endtag(tag)


def normal(text):
    return ' '.join(text.split())


def extract(message,recipients,day):
    part=message.get_body(preferencelist=('plain','html'))
    text=part.get_content() if part else ''
    if part and part.get_content_subtype()=='html':
        parser=MailText()
        parser.feed(text)
        text=''.join(parser.parts)
    text=text.replace('\r\n','\n').replace('\r','\n')
    subject=normal(str(message.get('subject') or ''))
    boundary=BOUNDARY.search(text)
    sent=text[:boundary.start()] if boundary else text
    history=text[len(sent):]
    reply=''
    # Only attribute a first, directly quoted Outlook reply matching the sole recipient.
    if len(recipients)==1 and history and not FORWARD.match(subject):
        first=re.sub(r'^[-_]{4,}[^\n]*\n\s*','',history.lstrip())
        if first.lower().startswith('from:'):
            headers=re.split(r'(?im)^subject:[^\n]*\n',first[5:],maxsplit=1)
            sender=headers[0].split('\n',1)[0]
            if (len(headers)==2 and len(headers[0])<16000 and not BOUNDARY.search(headers[0])
                    and sender_matches(sender,recipients[0])):
                reply=BOUNDARY.split(headers[1],1)[0]
    return day,subject,normal(sent),normal(reply),normal(history),int(len(recipients)>1)


def retain(db,people,originals):
    saved=0
    for receipt in db.execute("""SELECT id,digest,state FROM contact_imports
        WHERE source='sent-mail' AND state IN ('pending','attached')"""):
        for digest in people.get(receipt['digest'],()):
            fields=originals[digest]
            saved+=db.execute('INSERT OR IGNORE INTO mail_messages VALUES (?,?,?,?,?,?,?)',
                              (digest,*fields)).rowcount
            db.execute('INSERT OR IGNORE INTO mail_recipients VALUES (?,?)',(receipt['id'],digest))
    return saved


def hits(db,people,mode,topic,found):
    from .network_search import terms
    phrase=topic.strip('"“”')
    exact=phrase!=topic
    words=terms(phrase)
    if not phrase or (not exact and not words):
        return
    def excerpt(text):
        lower=text.casefold()
        if exact:
            if phrase not in lower:
                return
        elif not words<=terms(text):
            return
        pos=lower.find(phrase)
        if pos<0:
            pos=min((lower.find(w) for w in words if w in lower),default=0)
        start=max(0,pos-95)
        return ('…' if start else '')+text[start:start+320]+('…' if len(text)>start+320 else '')
    for r in db.execute("""SELECT DISTINCT i.contact,m.* FROM mail_messages m
            JOIN mail_recipients l ON l.message=m.digest JOIN contact_imports i ON i.id=l.receipt
            WHERE i.source='sent-mail' AND i.state='attached' AND i.contact IN (SELECT id FROM active_contacts)"""):
        key=r['contact']
        if key not in people:
            continue
        sections=[]
        if mode not in ('speaker','incoming'):
            sections.append(('sent','You wrote'))
            if mode!='outgoing':
                sections.append(('subject','Email subject'))
        if mode not in ('mail','outgoing','recipient'):
            sections.append(('reply',people[key]['name']+' wrote in a quoted reply'))
        if mode=='mail_original':
            sections.append(('history','Quoted or forwarded text'))
        for section,label in sections:
            snippet=excerpt(r[section])
            if snippet:
                source='Group email' if r['is_group'] else 'Sent mail'
                found[key].append(dict(text=snippet,day=r['day'],original=True,
                    speaker='You' if section=='sent' else people[key]['name'] if section=='reply' else '',
                    attribution=label,ref=source+' · '+(r['subject'][:160] or '(No subject)')))
                break
