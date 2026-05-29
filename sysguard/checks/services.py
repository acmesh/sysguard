"""Per-service health: process alive AND expected port(s) listening."""
from __future__ import annotations

import re

from ..util import run


def _process_alive(pattern: str) -> tuple[bool, int]:
    """Return (alive, count) by matching `ps -eo comm,args` against a regex."""
    rc, out, _ = run(["ps", "-eo", "args="])
    if rc != 0:
        return False, 0
    rx = re.compile(pattern)
    count = 0
    for line in out.splitlines():
        # skip our own ps/grep noise
        if "sysguard" in line:
            continue
        if rx.search(line):
            count += 1
    return count > 0, count


def check_service(svc: dict, listening: list[dict]) -> dict:
    name = svc.get("name", "?")
    if not svc.get("enabled", True):
        return {"name": name, "enabled": False, "ok": True, "skipped": True}

    pattern = svc.get("process_match", re.escape(name))
    want_ports = set(svc.get("ports", []))

    proc_ok, proc_count = _process_alive(pattern)
    listening_ports = {s["port"] for s in listening}
    missing_ports = sorted(p for p in want_ports if p not in listening_ports)
    ports_ok = len(missing_ports) == 0

    ok = proc_ok and ports_ok

    if ok:
        severity = "info"
        detail = f"process up ({proc_count}), ports {sorted(want_ports)} listening"
    elif not proc_ok:
        severity = "critical"
        detail = "process not running"
    else:  # process up but a port isn't listening -> likely blocked/hung
        severity = "critical"
        detail = f"process up but port(s) not listening: {missing_ports}"

    return {
        "name": name,
        "enabled": True,
        "ok": ok,
        "process_ok": proc_ok,
        "process_count": proc_count,
        "ports_ok": ports_ok,
        "missing_ports": missing_ports,
        "init_name": svc.get("init_name", name),
        "severity": severity,
        "detail": detail,
    }


def check_all(services: list[dict], listening: list[dict]) -> list[dict]:
    return [check_service(s, listening) for s in services]
