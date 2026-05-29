"""Send mail through the local MTA (sendmail interface). No SMTP creds needed."""
from __future__ import annotations

import subprocess

from ..util import which


def send(subject: str, body: str, to_addr: str, from_addr: str) -> tuple[bool, str]:
    sendmail = which("sendmail") or "/usr/sbin/sendmail"
    msg = (
        f"From: {from_addr}\n"
        f"To: {to_addr}\n"
        f"Subject: {subject}\n"
        f"Content-Type: text/plain; charset=utf-8\n\n"
        f"{body}\n"
    )
    try:
        p = subprocess.run(
            [sendmail, "-t", "-oi"],
            input=msg,
            text=True,
            capture_output=True,
            timeout=30,
            check=False,
        )
        if p.returncode == 0:
            return True, "sent via sendmail"
        return False, f"sendmail rc={p.returncode}: {p.stderr.strip()}"
    except FileNotFoundError:
        return False, "sendmail not found (is the local MTA installed?)"
    except subprocess.TimeoutExpired:
        return False, "sendmail timeout"
