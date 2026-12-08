"""Send one Telegram message. Usage: ping.py "short text, no secrets".
Env: TG_TOKEN, TG_CHAT_ID (direct send). Or, to keep the secrets on ANOTHER host: set PING_SSH_HOST (user@host), PING_SSH_KEY and
PING_REMOTE_ENV (path of an env file on that host holding TOKEN=... and CHAT_ID=...); then nothing secret ever touches this machine.
Optional PING_PREFIX (default empty) is put in front of the text. Stdlib only."""
import subprocess, sys, os, re, html, urllib.request, urllib.parse

def body(text):
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\g<1></b>', html.escape(os.environ.get('PING_PREFIX', '') + text, quote=False))

def send_direct(text):
    d = urllib.parse.urlencode({'chat_id': os.environ['TG_CHAT_ID'], 'text': body(text), 'parse_mode': 'HTML'}).encode()
    return 'sent %s' % urllib.request.urlopen('https://api.telegram.org/bot%s/sendMessage' % os.environ['TG_TOKEN'], d, timeout=20).status

def send_remote(text):
    remote = ("python3 -c \"import sys,urllib.request,urllib.parse;"
              "e=dict(l.strip().split('=',1) for l in open('%s') if '=' in l);"
              "d=urllib.parse.urlencode({'chat_id':e['CHAT_ID'],'text':sys.stdin.read(),'parse_mode':'HTML'}).encode();"
              "print('sent',urllib.request.urlopen('https://api.telegram.org/bot%%s/sendMessage'%%e['TOKEN'],d,timeout=20).status)\"") % os.environ['PING_REMOTE_ENV']
    cmd = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10']
    if os.environ.get('PING_SSH_KEY'): cmd += ['-i', os.path.expanduser(os.environ['PING_SSH_KEY'])]
    r = subprocess.run(cmd + [os.environ['PING_SSH_HOST'], remote], input=body(text).encode('utf-8'), capture_output=True, timeout=40)
    return r.stdout.decode().strip() or r.stderr.decode()[-200:]

def main(argv):
    text = ' '.join(argv)[:3500]
    if not text: sys.exit('no text')
    if os.environ.get('PING_SSH_HOST'): return send_remote(text)
    if not (os.environ.get('TG_TOKEN') and os.environ.get('TG_CHAT_ID')): sys.exit('set TG_TOKEN and TG_CHAT_ID (or PING_SSH_HOST)')
    return send_direct(text)

if __name__ == '__main__':
    print(main(sys.argv[1:]))
