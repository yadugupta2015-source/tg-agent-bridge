#!/usr/bin/env python3
"""Telegram bot server for a phone-to-laptop agent bridge (stdlib only, Python 3.9+, POSIX because of fcntl).
ONE poller only: an exclusive flock on <BRIDGE_DIR>/bot.lock, so a second start exits at once (two pollers cause Telegram HTTP 409).
Config from environment (see .env.example): TG_TOKEN, TG_CHAT_ID, optional BRIDGE_DIR (default: this folder), BRIDGE_INBOX (default ~/agent-inbox).
Replies ONLY to TG_CHAT_ID; other senders are ignored. Text is data, never executed or used as a path.
Commands: /status  /todo  /note <text>  /help.  /status and /todo show files another process pushes into BRIDGE_DIR (status.txt, todo.txt, with their age).
/note writes ONE new file in BRIDGE_INBOX (never overwrites). Usage: tg_bot_server.py [--once] [--test-handle]"""
import os, re, sys, json, time, fcntl, datetime as dt, urllib.request, urllib.parse
D = os.environ.get('BRIDGE_DIR') or os.path.dirname(os.path.abspath(__file__)); INBOX = os.path.expanduser(os.environ.get('BRIDGE_INBOX', '~/agent-inbox')); STATE = os.path.join(D, 'bot_state.json')


E = {'TOKEN': os.environ.get('TG_TOKEN', ''), 'CHAT_ID': os.environ.get('TG_CHAT_ID', '')}
try: CID = int(E['CHAT_ID']); assert E['TOKEN']
except (ValueError, AssertionError): sys.exit('tg_bot_server: TG_TOKEN / TG_CHAT_ID not set (bot not started)')


def api(method, **p):
    d = urllib.parse.urlencode(p).encode()
    return json.load(urllib.request.urlopen('https://api.telegram.org/bot%s/%s' % (E['TOKEN'], method), d, timeout=40))


def age(path):
    try: m = (time.time() - os.path.getmtime(path)) / 60; return 'pushed %d min ago' % m if m < 180 else 'pushed %.1f h ago' % (m / 60)
    except OSError: return 'not pushed yet'


def esc(x):
    return x.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def sect(header, lines):
    """<b>Header</b> on its own line, then '• ' bullets, one fact per line."""
    return '<b>%s</b>\n%s' % (esc(header), '\n'.join('• ' + esc(l) for l in lines))


def cut(t, n):
    """Cut at a section boundary so an HTML tag is never split."""
    if len(t) <= n: return t
    return t[:n].rsplit('\n\n', 1)[0]


def show(name, n):
    p = os.path.join(D, name)
    try:
        body = cut(open(p, encoding='utf-8', errors='replace').read(), n)   # files are pushed already formatted (HTML sections)
        return body + '\n\n' + sect('Freshness', [age(p)])
    except OSError: return sect('Blocked', ['%s is not on the server yet' % name, 'something has to push it'])


def note(text):
    text = text.strip()[:4000]
    if not text: return sect('Usage', ['/note your text here'])
    os.makedirs(INBOX, exist_ok=True)
    slug = re.sub(r'[^a-z0-9]+', '-', ' '.join(text.lower().split()[:5])).strip('-')[:40] or 'note'
    base = '%s_tg-%s' % (dt.date.today(), slug); p = os.path.join(INBOX, base + '.md'); i = 2
    while os.path.exists(p): p = os.path.join(INBOX, '%s-%d.md' % (base, i)); i += 1
    open(p, 'w', encoding='utf-8').write('# Note from Telegram %s\n\n%s\n' % (dt.datetime.now().strftime('%Y-%m-%d %H:%M'), text))
    return sect('Done', ['Saved ' + os.path.basename(p)]) + '\n\n' + sect('Next', ['your laptop can pull it from the inbox folder'])


HELP = (sect('Commands', ['/status: where things stand', '/todo: what needs you', '/note text: save a note to the inbox', '/help: this list']) + '\n\n'
        + sect('Limits', ['I only answer this chat', 'voice notes are not supported on this bot']))


def handle(u):
    m = u.get('message') or {}
    if (m.get('chat') or {}).get('id') != CID: return None
    if m.get('voice') or m.get('audio'): return sect('Blocked', ['voice notes are not supported on the server bot yet']) + '\n\n' + sect('Next', ['type /note and your text'])
    t = (m.get('text') or '').strip()
    if not t.startswith('/'): return sect('Next', ['send /help for the commands'])
    c, _, rest = t.partition(' '); c = c.split('@')[0].lower()
    if c == '/status': return show('status.txt', 3500)
    if c == '/todo': return show('todo.txt', 3500)
    if c == '/note': return note(rest)
    if c in ('/help', '/start'): return HELP
    return sect('Blocked', ['unknown command']) + '\n\n' + sect('Next', ['send /help'])


def main():
    lk = open(os.path.join(D, 'bot.lock'), 'w')
    try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: print('another poller holds the lock; exiting'); return
    try: st = json.load(open(STATE)) if os.path.exists(STATE) else {'offset': 0}
    except Exception: st = {'offset': 0}   # corrupt state file: start clean
    while True:
        try:
            r = api('getUpdates', offset=st['offset'], timeout=25, allowed_updates=json.dumps(['message']))
            for u in r.get('result', []):
                st['offset'] = u['update_id'] + 1
                try: rep = handle(u)
                except Exception as ex: rep = sect('Blocked', ['error: ' + type(ex).__name__])
                if rep: api('sendMessage', chat_id=CID, text=cut(rep, 3900), parse_mode='HTML')
                json.dump(st, open(STATE, 'w'))
        except Exception as ex:
            print(time.strftime('%F %T'), 'poll error', type(ex).__name__, flush=True); time.sleep(10)
        if '--once' in sys.argv: return


if __name__ == '__main__':
    if '--test-handle' in sys.argv:
        for t in ('/help', '/status', '/todo', '/note TEST note from the self-test', 'hello'):
            print(t, '->', (handle({'message': {'chat': {'id': CID}, 'text': t}}) or 'IGNORED')[:90].replace('\n', ' | '))
        print('other chat ->', handle({'message': {'chat': {'id': 1}, 'text': '/status'}}))
    else: main()
