# tg-agent-bridge

A tiny phone-to-laptop bridge for a local coding agent, over a Telegram bot. Standard library only (about 200 lines).

- `tg_bot_server.py`: long-polling bot. Commands `/status`, `/todo` (show files another process pushes), `/note <text>` (saves one file), `/help`. Answers only your chat id. One poller guaranteed by a file lock.
- `ping.py`: send one alert message from a script or agent. Can send directly, or over ssh so the bot token lives only on another host.
- `tg_pull.py`: pull lines from a JSONL file on a remote host (written by another process; this repo does not produce it) into a local JSONL inbox.

## Install
Python 3.9+, no dependencies. The server needs a POSIX system (`fcntl`); `ping.py` and `tg_pull.py` run anywhere.
```
cp .env.example .env     # fill TG_TOKEN and TG_CHAT_ID
set -a; . ./.env; set +a
python tg_bot_server.py
python ping.py "build finished"
```

## Test
`python -I -X utf8 test_bridge.py` (offline; no network, nothing is sent).

## Honest limits
- Tiny utility, not a framework. The space has bigger, richer bridges (multi-session, approvals).
- Text from Telegram is stored as data and never executed, but there is no per-command permission flow.
- Anyone with the bot token can read the bot's messages: keep `.env` private. Only one chat id is allowed; there is no multi-user mode.
- `/status` and `/todo` only show files you push yourself; the project does not generate them.
- No voice-note support.

Built with Claude Code. MIT licensed.
