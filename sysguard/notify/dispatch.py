"""Fan out a report to all enabled channels, honouring min_push_severity."""
from __future__ import annotations

import os

from ..util import log, sev_ge, write_json_atomic
from . import email as email_mod
from . import telegram as telegram_mod


def write_statusfile(state_dir: str, report: dict) -> str:
    path = os.path.join(state_dir, "status.json")
    write_json_atomic(path, report)
    return path


def dispatch(cfg, report: dict) -> None:
    """report = {host, time, overall_severity, summary, alerts:[...], full_text}."""
    n = cfg.notify
    sev = report.get("overall_severity", "info")
    summary = report.get("summary", "")
    full_text = report.get("full_text", summary)
    host = report.get("host", "?")

    # status file + log always
    if n.get("statusfile_enabled", True):
        p = write_statusfile(cfg.state_dir, report)
        log(cfg.log_file, "info", f"status written to {p}")
    log(cfg.log_file, sev, f"cycle: {summary}")

    # push channels only when severity >= threshold
    threshold = n.get("min_push_severity", "warning")
    if not sev_ge(sev, threshold):
        return

    subject = f"[sysguard:{sev.upper()}] {host} - {summary[:80]}"

    if n.get("email_enabled", True):
        ok, info = email_mod.send(
            subject, full_text, n.get("email_to", "root@localhost"),
            n.get("email_from", "sysguard@localhost"),
        )
        log(cfg.log_file, "info" if ok else "error", f"email: {info}")

    if n.get("telegram_enabled", False):
        ok, info = telegram_mod.send(
            n.get("telegram_bot_token", ""),
            n.get("telegram_chat_id", ""),
            f"{subject}\n\n{full_text}",
        )
        log(cfg.log_file, "info" if ok else "error", f"telegram: {info}")
