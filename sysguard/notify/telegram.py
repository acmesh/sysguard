"""Telegram Bot API push using only stdlib urllib (no requests dependency)."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request


def send(bot_token: str, chat_id: str, text: str) -> tuple[bool, str]:
    if not bot_token or not chat_id:
        return False, "telegram bot_token/chat_id not configured"
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    # Telegram caps messages at 4096 chars
    payload = urllib.parse.urlencode(
        {"chat_id": chat_id, "text": text[:4000], "disable_web_page_preview": "true"}
    ).encode()
    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode())
            if body.get("ok"):
                return True, "sent"
            return False, f"telegram api: {body}"
    except urllib.error.HTTPError as exc:
        return False, f"telegram http {exc.code}: {exc.read().decode()[:200]}"
    except (urllib.error.URLError, TimeoutError) as exc:
        return False, f"telegram network error: {exc}"
