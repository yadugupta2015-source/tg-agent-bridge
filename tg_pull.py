"""Pull lines from a JSONL file on a remote host (appended by another process; tg_bot_server.py in this repo does not write it), into a local JSONL inbox, stamped with the local clock.
Env: BRIDGE_SSH_HOST (user@host), BRIDGE_SSH_KEY (optional), BRIDGE_REMOTE_FILE (default ~/bridge/tg_tasks.jsonl), BRIDGE_LOCAL_DIR (default ./inbox).
Count of lines already pulled is kept in <BRIDGE_LOCAL_DIR>/tg_pull_state.json; nothing is deleted on the server.
Usage: tg_pull.py [--fake FILE]  (--fake: read lines from FILE instead of ssh; dry-run). Prints the number of new lines. Stdlib only."""
import os, sys, json, subprocess, datetime
LOCAL = os.environ.get('BRIDGE_LOCAL_DIR') or os.path.join(os.getcwd(), 'inbox')
REMOTE = os.environ.get('BRIDGE_REMOTE_FILE', '~/bridge/tg_tasks.jsonl')

def pull(fake=None):
    os.makedirs(LOCAL, exist_ok=True)
    inbox = os.path.join(LOCAL, 'TELEGRAM-INBOX.jsonl'); st = os.path.join(LOCAL, 'tg_pull_state.json')
    n = json.load(open(st))['n'] if os.path.exists(st) else 0
    if fake: raw = open(fake, encoding='utf-8').read()
    else:
        cmd = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10']
        if os.environ.get('BRIDGE_SSH_KEY'): cmd += ['-i', os.path.expanduser(os.environ['BRIDGE_SSH_KEY'])]
        r = subprocess.run(cmd + [os.environ['BRIDGE_SSH_HOST'], 'touch %s; tail -n +%d %s' % (REMOTE, n + 1, REMOTE)], capture_output=True, timeout=40)
        if r.returncode: raise RuntimeError('ssh failed rc=%d' % r.returncode)
        raw = r.stdout.decode('utf-8')
    k = 0
    with open(inbox, 'a', encoding='utf-8') as f:
        for ln in raw.splitlines():
            try: u = json.loads(ln)
            except ValueError: n += 1; continue
            row = {'time': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'update_id': u.get('update_id'), 'text': u.get('text'), 'status': 'pending'}   # text is data, never run
            f.write(json.dumps(row, ensure_ascii=False) + '\n'); n += 1; k += 1
    if not fake: json.dump({'n': n}, open(st, 'w'))
    return k

if __name__ == '__main__':
    print(pull(sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == '--fake' else None))
