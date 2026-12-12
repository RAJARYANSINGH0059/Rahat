"""Outbound notification hooks. DEFAULT: append to out/outbox.jsonl (nothing leaves the machine).
Live Telegram / Slack only when env vars are set, and only for a chat/webhook YOU control (never real merchants).
NOT TESTED LIVE in this repo (no tokens were available); unit tests use an injected fake sender.
Telegram Bot API: POST https://api.telegram.org/bot<TOKEN>/sendMessage {chat_id, text}.
Slack incoming webhook: POST <SLACK_WEBHOOK_URL> {"text": ...}.
"""
import json, os, pathlib, time, urllib.request

OUTBOX = pathlib.Path(__file__).resolve().parent.parent / "out" / "outbox.jsonl"


def _post(url, payload, timeout=10):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status


def notify(text, kind="info", sender=_post, outbox=None):
    """Returns list of channel results. Always logs; sends live only if configured."""
    results = []
    p = pathlib.Path(outbox) if outbox else OUTBOX
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.write(json.dumps({"ts": time.time(), "kind": kind, "text": text, "synthetic": True}, ensure_ascii=False) + "\n")
    results.append("log")
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if tok and chat:
        try:
            sender(f"https://api.telegram.org/bot{tok}/sendMessage", {"chat_id": chat, "text": text})
            results.append("telegram")
        except Exception as e:  # never break the workflow on a notification failure
            results.append(f"telegram_failed:{type(e).__name__}")
    hook = os.environ.get("SLACK_WEBHOOK_URL")
    if hook:
        try:
            sender(hook, {"text": text})
            results.append("slack")
        except Exception as e:
            results.append(f"slack_failed:{type(e).__name__}")
    return results
