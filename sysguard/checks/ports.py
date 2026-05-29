"""Listening-port discovery and allowlist auditing.

Prefers `ss -tulnpH`; falls back to `netstat -tulnp`. No third-party deps.
"""
from __future__ import annotations

import re

from ..util import run, which

_LOOPBACK = {"127.0.0.1", "::1", "::ffff:127.0.0.1"}


def _is_loopback(addr: str) -> bool:
    addr = addr.strip("[]")
    return addr in _LOOPBACK or addr.startswith("127.")


def _parse_ss(out: str) -> list[dict]:
    """Parse `ss -tulnpH` rows. Columns: Netid State Recv-Q Send-Q Local Peer [Process]."""
    sockets = []
    for line in out.splitlines():
        line = line.rstrip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        netid = parts[0]
        local = parts[4]
        proc = ""
        m = re.search(r'users:\(\("([^"]+)"', line)
        if m:
            proc = m.group(1)
        # local is host:port; host may be * or [::] etc. Split on last colon.
        if ":" not in local:
            continue
        host, _, port = local.rpartition(":")
        try:
            portn = int(port)
        except ValueError:
            continue
        sockets.append(
            {
                "proto": netid,
                "addr": host or "*",
                "port": portn,
                "loopback": _is_loopback(host),
                "process": proc,
            }
        )
    return sockets


def _parse_netstat(out: str) -> list[dict]:
    sockets = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) < 4 or not parts[0].startswith(("tcp", "udp")):
            continue
        proto = parts[0]
        local = parts[3]
        # tcp rows have State col; udp do not. Process is last col like 1234/name
        proc = ""
        for tok in parts:
            m = re.match(r"\d+/(\S+)", tok)
            if m:
                proc = m.group(1)
        host, _, port = local.rpartition(":")
        try:
            portn = int(port)
        except ValueError:
            continue
        sockets.append(
            {
                "proto": proto,
                "addr": host or "*",
                "port": portn,
                "loopback": _is_loopback(host),
                "process": proc,
            }
        )
    return sockets


def get_listening() -> list[dict]:
    if which("ss"):
        rc, out, _ = run(["ss", "-tulnpH"])
        if rc == 0:
            return _parse_ss(out)
        # older ss without -H: strip header
        rc, out, _ = run(["ss", "-tulnp"])
        if rc == 0:
            return _parse_ss("\n".join(out.splitlines()[1:]))
    if which("netstat"):
        rc, out, _ = run(["netstat", "-tulnp"])
        if rc == 0:
            return _parse_netstat(out)
    return []


def audit(listening: list[dict], allow: list[int], ignore_loopback: bool) -> dict:
    allow_set = set(allow)
    unexpected = []
    seen_ports = set()
    for s in listening:
        seen_ports.add(s["port"])
        if s["port"] in allow_set:
            continue
        if ignore_loopback and s["loopback"]:
            continue
        unexpected.append(s)
    return {
        "listening_count": len(listening),
        "unexpected": unexpected,
        "ports": sorted(seen_ports),
    }
