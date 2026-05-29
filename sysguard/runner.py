"""Orchestrate one monitoring cycle: services -> ports -> malware -> restart -> notify."""
from __future__ import annotations

from .actions import restart as restart_mod
from .checks import malware as malware_mod
from .checks import ports as ports_mod
from .checks import services as services_mod
from .notify import dispatch as dispatch_mod
from .util import now_iso

_SEV_ORDER = {"info": 0, "warning": 1, "critical": 2}


def _max_sev(a: str, b: str) -> str:
    return a if _SEV_ORDER.get(a, 0) >= _SEV_ORDER.get(b, 0) else b


def run_cycle(cfg, deep: bool = False, do_restart: bool = True) -> dict:
    overall = "info"
    alerts: list[str] = []
    lines: list[str] = []

    listening = ports_mod.get_listening()

    # --- services ---
    svc_results = services_mod.check_all(cfg.services, listening)
    restart_results = []
    for r in svc_results:
        if r.get("skipped"):
            continue
        if r["ok"]:
            lines.append(f"OK   {r['name']}: {r['detail']}")
        else:
            overall = _max_sev(overall, r["severity"])
            alerts.append(f"{r['name']} DOWN: {r['detail']}")
            lines.append(f"FAIL {r['name']}: {r['detail']}")
            if do_restart:
                res = restart_mod.attempt_restart(r["init_name"], cfg)
                restart_results.append(res)
                tag = "restarted" if res["restarted"] else "no-restart"
                lines.append(f"  -> {tag}: {res['reason']}")
                alerts.append(f"{r['name']} restart: {res['reason']}")

    # --- ports ---
    audit = ports_mod.audit(
        listening, cfg.ports.get("allow", []), cfg.ports.get("ignore_loopback", True)
    )
    if audit["unexpected"]:
        overall = _max_sev(overall, "warning")
        for s in audit["unexpected"]:
            desc = f"{s['proto']} {s['addr']}:{s['port']} ({s['process'] or 'unknown'})"
            alerts.append(f"unexpected listening port: {desc}")
            lines.append(f"PORT unexpected: {desc}")
    lines.append(f"ports listening: {audit['ports']}")

    # --- malware ---
    mw = malware_mod.scan(cfg, deep=deep)
    if not mw.get("skipped"):
        overall = _max_sev(overall, mw["severity"])
        if mw["findings"]:
            for f in mw["findings"]:
                alerts.append(f"malware: {f}")
                lines.append(f"MALWARE {mw['severity']}: {f}")
        else:
            lines.append(f"malware scan clean (deep={deep})")

    summary = (
        f"{sum(1 for r in svc_results if r.get('ok') and not r.get('skipped'))} ok, "
        f"{len(alerts)} alert(s)"
    )
    header = f"sysguard report - {cfg.general['hostname']} - {now_iso()} - severity={overall}"
    full_text = header + "\n" + "=" * len(header) + "\n" + "\n".join(lines)
    if alerts:
        full_text += "\n\nALERTS:\n- " + "\n- ".join(alerts)

    report = {
        "host": cfg.general["hostname"],
        "time": now_iso(),
        "deep": deep,
        "overall_severity": overall,
        "summary": summary,
        "alerts": alerts,
        "services": svc_results,
        "restarts": restart_results,
        "ports": audit,
        "malware": mw,
        "full_text": full_text,
    }

    dispatch_mod.dispatch(cfg, report)
    return report
