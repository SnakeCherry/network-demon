"""Owner-only Telegram intake. This client has no send or webhook operations."""
import hashlib
import http.client
import json
import os
import re
import time
from contextlib import closing

from . import store

LIMIT = 20_000_000
WEEK = 7*86400


class Unavailable(Exception):
    """Transient transport errors never include a URL or bot credential."""


class Bot:
    def __init__(self, token):
        if not re.fullmatch(r'[1-9]\d*:[\w-]+', token, re.ASCII):
            raise ValueError('Set ND_TELEGRAM_TOKEN for a dedicated bot')
        self.id = int(token.split(':')[0])
        self._token = token

    def request(self, method, payload=None, *, file=False):
        if file:
            if not re.fullmatch(r'[\w/-]+\.\w+', method, re.ASCII):
                raise Unavailable('Invalid Telegram media path')
        elif method not in ('getUpdates', 'getFile'):
            raise ValueError('Unsupported Telegram method')
        path = ('/file/bot' if file else '/bot') + self._token + '/' + method
        try:
            with closing(http.client.HTTPSConnection('api.telegram.org', timeout=55)) as conn:
                if file:
                    conn.request('GET', path)
                else:
                    conn.request('POST', path, json.dumps(payload), {'Content-Type':'application/json'})
                response = conn.getresponse()
                if response.status in (401, 404, 409) and not file:
                    raise ValueError('Check bot credentials, existing webhook or competing poller')
                if response.status != 200:
                    raise Unavailable(f'Telegram returned HTTP {response.status}')
                raw = response.read(LIMIT+1)
                if len(raw) > LIMIT:
                    raise ValueError('Telegram response exceeds local limit')
                if file:
                    return raw
                data = json.loads(raw)
                if not data.get('ok'):
                    raise Unavailable('Telegram request rejected')
                return data['result']
        except (OSError, http.client.HTTPException, json.JSONDecodeError, KeyError):
            raise Unavailable('Telegram request failed') from None

    def download(self, file_id):
        info = self.request('getFile', {'file_id': file_id})
        raw = self.request(info['file_path'], file=True)
        if len(raw) != info.get('file_size', len(raw)):
            raise Unavailable('Incomplete media download')
        return raw


def offset(db, bot, now):
    row = db.execute('SELECT * FROM tg_cursor WHERE bot=?', (bot,)).fetchone()
    return row['next_id'] if row and now-row['received'] < WEEK else 0


def _advance(db, bot, number, now):
    current = offset(db, bot, now)
    if number >= current:
        db.execute('INSERT OR REPLACE INTO tg_cursor VALUES (?,?,?)', (bot, number+1, now))


def _message(event, owner):
    msg = event.get('message', {})
    sender, chat = msg.get('from', {}), msg.get('chat', {})
    if (chat.get('type') != 'private' or chat.get('id') != owner or sender.get('id') != owner
            or sender.get('is_bot') is not False or msg.get('forward_origin')
            or msg.get('via_bot') or msg.get('sender_chat') or msg.get('message_id', 0) <= 0):
        return None
    if 'voice' in msg:
        return msg, 'voice', msg['voice']
    if msg.get('photo'):
        return msg, 'image', max(msg['photo'], key=lambda f: f['width']*f['height'])
    if msg.get('document', {}).get('mime_type') in ('image/png', 'image/jpeg'):
        return msg, 'image', msg['document']
    if msg.get('text', '').strip() and not msg['text'].startswith('/'):
        return msg, 'text', None
    return None


def receive(db, bot, owner, event, now=None):
    now = int(time.time()) if now is None else now
    number = event['update_id']
    parsed = _message(event, owner)
    with db:
        db.execute('BEGIN IMMEDIATE')
        if not parsed:
            _advance(db, bot.id, number, now)
            return 'ignored'
        msg, kind, media = parsed
        mid = msg['message_id']
        prior = db.execute('''SELECT id,state FROM tg_inbox WHERE bot=? AND
                            (event=? OR (chat=? AND message=?))''',
                           (bot.id, number, owner, mid)).fetchone()
        if prior and prior['state'] != 'downloading':
            _advance(db, bot.id, number, now)
            return 'replay'
        if not prior:
            parent = msg.get('reply_to_message', {})
            reply = parent.get('message_id') if parent.get('chat', {}).get('id') == owner else None
            key = db.execute('''INSERT INTO tg_inbox(bot,event,chat,message,kind,sent,reply,body,state)
                               VALUES (?,?,?,?,?,?,?,?,?)''',
                             (bot.id, number, owner, mid, kind, msg['date'], reply,
                              msg.get('text', msg.get('caption', '')), 'downloading' if media else 'queued')).lastrowid
            if kind in ('voice', 'text'):
                store._pause_drafts(db)
        else:
            key = prior['id']
        if media is None:
            _advance(db, bot.id, number, now)
            return 'queued'

    # Avoid holding the SQLite writer lock during I/O. On interruption Telegram
    # retains the unacknowledged update, and the owner can see the pending row.
    raw = digest = None
    state = 'unsupported'
    if media.get('file_size', 0) <= LIMIT:
        raw = bot.download(media['file_id'])
        if not raw or len(raw) != media.get('file_size', len(raw)):
            raise Unavailable('Incomplete media download')
        valid = (raw.startswith(b'OggS') and b'OpusHead' in raw[:128] if kind == 'voice'
                 else raw.startswith((b'\xff\xd8\xff', b'\x89PNG\r\n\x1a\n')))
        if len(raw) <= LIMIT and valid:
            digest = hashlib.sha256(raw).hexdigest()
            state = 'queued'
        else:
            raw = None
    with db:
        db.execute('BEGIN IMMEDIATE')
        if digest and db.execute('SELECT 1 FROM tg_inbox WHERE digest=? AND id<>?', (digest,key)).fetchone():
            state = 'duplicate'
        db.execute("""UPDATE tg_inbox SET state=?,payload=?,digest=?
                      WHERE id=? AND state='downloading'""", (state, raw, digest, key))
        _advance(db, bot.id, number, now)
    return state


def poll(db, bot, owner, timeout=25):
    if owner <= 0:
        raise ValueError('Set ND_TELEGRAM_OWNER to the numeric private user ID')
    updates = bot.request('getUpdates', dict(offset=offset(db, bot.id, int(time.time())),
                                            timeout=timeout, limit=25, allowed_updates=['message']))
    return [receive(db, bot, owner, event) for event in sorted(updates, key=lambda e: e['update_id'])]


def listen(db, once=False):
    bot = Bot(os.environ.pop('ND_TELEGRAM_TOKEN', ''))
    owner = int(os.environ.get('ND_TELEGRAM_OWNER', '0'))
    delay = 2
    while True:
        try:
            outcomes = poll(db, bot, owner, 1 if once else 25)
            if outcomes:
                print(json.dumps(outcomes), flush=True)
            delay = 2
            if once:
                return
        except Unavailable as error:
            if once:
                raise ValueError(str(error)) from None
            print(f'{error}. Retrying in {delay}s', flush=True)
            time.sleep(delay)
            delay = min(delay*2, 120)
