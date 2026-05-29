"""Restart sysvinit services with a cooldown and a bounded retry budget.

State persisted in <state_dir>/restart_state.json:
  { "apache2": {"last_attempt": ts, "attempts": [ts, ...]} }

A service is restarted only if:
  * restarts are enabled in config, and
  * cooldown_sec has elapsed since the last attempt, and
  * fewer than max_retries attempts occurred within retry_window_sec.
"""
from __future__ import annotations

import os

from ..util import now_ts, read_json, run, which, write_json_atomic

_STATE_NAME = "restart_state.json"


def _state_path(state_dir: str) -> str:
    return os.path.join(state_dir, _STATE_NAME)


def _service_cmd(init_name: str) -> list[str]:
    """Prefer `service`, fall back to /etc/init.d script (Devuan sysvinit)."""
    if which("service"):
        return ["service", init_name, "restart"]
    return [f"/etc/init.d/{init_name}", "restart"]


def attempt_restart(init_name: str, cfg) -> dict:
    rcfg = cfg.restart
    state_path = _state_path(cfg.state_dir)
    state = read_json(state_path, {})
    rec = state.get(init_name, {"last_attempt": 0, "attempts": []})
    now = now_ts()

    if not rcfg.get("enabled", True):
        return {"restarted": False, "reason": "restart disabled in config", "init_name": init_name}

    # cooldown
    if now - rec.get("last_attempt", 0) < rcfg.get("cooldown_sec", 300):
        return {"restarted": False, "reason": "within cooldown window", "init_name": init_name}

    # retry budget within window
    window = rcfg.get("retry_window_sec", 3600)
    recent = [t for t in rec.get("attempts", []) if now - t < window]
    if len(recent) >= rcfg.get("max_retries", 3):
        return {
            "restarted": False,
            "reason": f"max_retries ({rcfg.get('max_retries', 3)}) reached in window",
            "init_name": init_name,
        }

    # do it
    cmd = _service_cmd(init_name)
    rc, out, err = run(cmd, timeout=120)
    recent.append(now)
    state[init_name] = {"last_attempt": now, "attempts": recent}
    write_json_atomic(state_path, state)

    return {
        "restarted": rc == 0,
        "reason": "restart ok" if rc == 0 else f"restart failed rc={rc}",
        "init_name": init_name,
        "cmd": " ".join(cmd),
        "stderr": (err or out).strip()[-300:],
        "attempt_number": len(recent),
    }
