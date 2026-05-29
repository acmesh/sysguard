"""sysguard command-line entry point.

Subcommands:
  check        quick cycle (services + ports + light heuristics), with restarts
  deep         full cycle incl. maldet scan + SUID/integrity baseline compare
  scan         malware scan only (no service restarts)
  baseline     (re)build SUID + watch-path integrity baselines
  status       print last status.json
  test-notify  send a test message to all enabled channels
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__
from .checks import malware as malware_mod
from .config import DEFAULT_CONFIG_PATH, load_config
from .notify import dispatch as dispatch_mod
from .runner import run_cycle
from .util import now_iso, read_json


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("-c", "--config", default=None, help="path to config.toml")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sysguard", description="lightweight monitor/malware/service-control")
    parser.add_argument("--version", action="version", version=f"sysguard {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("check", "deep", "scan", "baseline", "status", "test-notify"):
        sp = sub.add_parser(name)
        _add_common(sp)

    args = parser.parse_args(argv)
    cfg = load_config(args.config)

    if args.cmd == "check":
        rep = run_cycle(cfg, deep=False, do_restart=True)
        print(rep["full_text"])
        return 0 if rep["overall_severity"] == "info" else 1

    if args.cmd == "deep":
        rep = run_cycle(cfg, deep=True, do_restart=True)
        print(rep["full_text"])
        return 0 if rep["overall_severity"] == "info" else 1

    if args.cmd == "scan":
        res = malware_mod.scan(cfg, deep=True)
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok") else 1

    if args.cmd == "baseline":
        res = malware_mod.build_baselines(cfg)
        print(f"baselines built: {res}")
        return 0

    if args.cmd == "status":
        path = os.path.join(cfg.state_dir, "status.json")
        data = read_json(path, None)
        if data is None:
            print(f"no status file yet at {path}")
            return 1
        print(data.get("full_text", json.dumps(data, indent=2)))
        return 0

    if args.cmd == "test-notify":
        report = {
            "host": cfg.general["hostname"],
            "time": now_iso(),
            "overall_severity": "warning",
            "summary": "test notification",
            "alerts": ["this is a sysguard test alert"],
            "full_text": f"sysguard test notification from {cfg.general['hostname']} at {now_iso()}",
        }
        dispatch_mod.dispatch(cfg, report)
        print("test dispatched (check log, email, telegram, status.json)")
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
