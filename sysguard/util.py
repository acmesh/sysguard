"""Shared helpers: command execution, time, logging, atomic JSON state."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def now_ts() -> float:
    return time.time()


def run(cmd: list[str], timeout: int = 30) -> tuple[int, str, str]:
    """Run a command without a shell. Returns (returncode, stdout, stderr)."""
    try:
        p = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"timeout after {timeout}s: {' '.join(cmd)}"


def which(name: str) -> str | None:
    return shutil.which(name)


def log(log_file: str, level: str, msg: str) -> None:
    """Append a line to the log file and echo to stderr."""
    line = f"{now_iso()} [{level.upper()}] {msg}"
    try:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        with open(log_file, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError as exc:
        print(f"{now_iso()} [ERROR] cannot write log {log_file}: {exc}", file=sys.stderr)
    print(line, file=sys.stderr)


def read_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json_atomic(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
    os.replace(tmp, path)


# severity ordering for thresholding
SEVERITY = {"info": 0, "warning": 1, "critical": 2}


def sev_ge(a: str, b: str) -> bool:
    return SEVERITY.get(a, 0) >= SEVERITY.get(b, 0)
