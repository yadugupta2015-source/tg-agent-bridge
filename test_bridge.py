"""Offline tests: no network, nothing sent. Run: python -I -X utf8 test_bridge.py  (fcntl is stubbed so it also runs on Windows)."""
import os, sys, types, tempfile, json, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T = tempfile.mkdtemp(); n = ok = 0
def chk(name, cond, info=''):
    global n, ok
    n += 1; ok += bool(cond); print('PASS' if cond else 'FAIL', name, '' if cond else info)
f = types.ModuleType('fcntl'); f.flock = lambda *a: None; f.LOCK_EX = 2; f.LOCK_NB = 4; sys.modules.setdefault('fcntl', f)

# 1 missing config: clean exit, no traceback
r = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-c', "import sys,types;f=types.ModuleType('fcntl');f.flock=lambda *a:0;f.LOCK_EX=f.LOCK_NB=1;sys.modules['fcntl']=f;sys.path.insert(0,%r);import tg_bot_server" % HERE], capture_output=True, text=True, env={})
chk('no TG_TOKEN/TG_CHAT_ID: clean exit', r.returncode != 0 and 'not set' in r.stderr and 'Traceback' not in r.stderr, r.stderr[-200:])

# 2 handle(): only the configured chat is answered; /note writes one file and never overwrites
os.environ.update(TG_TOKEN='0:test-value', TG_CHAT_ID='42', BRIDGE_DIR=T, BRIDGE_INBOX=os.path.join(T, 'inbox'))
import tg_bot_server as S
msg = lambda cid, t: {'message': {'chat': {'id': cid}, 'text': t}}
chk('other chat is ignored', S.handle(msg(1, '/status')) is None)
chk('/help answers in the right chat', 'Commands' in S.handle(msg(42, '/help')))
chk('plain text gets a hint, not an action', 'send /help' in S.handle(msg(42, 'hello')))
S.handle(msg(42, '/note same text')); S.handle(msg(42, '/note same text'))
chk('/note writes two distinct files', len(os.listdir(os.path.join(T, 'inbox'))) == 2, os.listdir(T))
chk('/status without a pushed file says so', 'not on the server yet' in S.handle(msg(42, '/status')))
open(os.path.join(T, 'status.txt'), 'w').write('<b>Done</b>\n- one')
chk('/status shows the pushed file with its age', 'Done' in S.handle(msg(42, '/status')) and 'pushed' in S.handle(msg(42, '/status')))

# 3 ping.py: builds a Bot API request from env (urlopen stubbed)
import urllib.request, ping
class R: status = 200
seen = []
urllib.request.urlopen = lambda url, data=None, timeout=0: (seen.append((url, data.decode())), R())[1]
os.environ.pop('PING_SSH_HOST', None)
out = ping.main(['hi', '**bold**'])
chk('ping sends to the bot URL with chat id and bold converted', out == 'sent 200' and '/sendMessage' in seen[0][0] and 'chat_id=42' in seen[0][1] and '%3Cb%3Ebold' in seen[0][1], seen)

# 4 tg_pull --fake: stamps rows, counts lines, bad JSON skipped
os.environ['BRIDGE_LOCAL_DIR'] = os.path.join(T, 'pull')
import tg_pull
fk = os.path.join(T, 'fake.jsonl'); open(fk, 'w').write(json.dumps({'update_id': 1, 'text': 'do x'}) + '\nnot json\n')
chk('tg_pull --fake reads one good line', tg_pull.pull(fk) == 1 and 'do x' in open(os.path.join(T, 'pull', 'TELEGRAM-INBOX.jsonl')).read())
print('TOTAL %d PASS %d FAIL %d' % (n, ok, n - ok)); sys.exit(0 if n == ok else 1)
