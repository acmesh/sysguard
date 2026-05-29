"""Load and normalise the TOML config (stdlib tomllib, no third-party deps)."""
from __future__ import annotations

import os
import socket

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError as exc:  # pragma: no cover
    raise SystemExit("sysguard requires Python 3.11+ (tomllib). Found older Python.") from exc

DEFAULT_CONFIG_PATH = "/usr/local/sysguard/etc/config.toml"

_DEFAULTS = {
    "general": {
        "hostname": "",
        "state_dir": "/usr/local/sysguard/var",
        "log_file": "/usr/local/sysguard/var/log/sysguard.log",
    },
    "notify": {
        "email_enabled": True,
        "email_to": "root@localhost",
        "email_from": "sysguard@localhost",
        "telegram_enabled": False,
        "telegram_bot_token": "",
        "telegram_chat_id": "",
        "statusfile_enabled": True,
        "min_push_severity": "warning",
    },
    "restart": {
        "enabled": True,
        "cooldown_sec": 300,
        "max_retries": 3,
        "retry_window_sec": 3600,
    },
    "ports": {
        "allow": [22, 80, 443, 3306, 5432, 11211],
        "ignore_loopback": True,
    },
    "malware": {
        "enabled": True,
        "maldet_enabled": True,
        "scan_paths": ["/var/www"],
        "watch_paths": ["/etc/cron.d", "/etc/cron.daily", "/etc/init.d", "/etc/rc.local"],
        "suid_baseline": True,
        "world_writable_check": True,
    },
    "services": [],
}


def _merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class Config:
    def __init__(self, data: dict):
        self.data = data
        if not self.general["hostname"]:
            self.general["hostname"] = socket.gethostname()
        os.makedirs(self.general["state_dir"], exist_ok=True)

    # convenience accessors
    @property
    def general(self) -> dict:
        return self.data["general"]

    @property
    def notify(self) -> dict:
        return self.data["notify"]

    @property
    def restart(self) -> dict:
        return self.data["restart"]

    @property
    def ports(self) -> dict:
        return self.data["ports"]

    @property
    def malware(self) -> dict:
        return self.data["malware"]

    @property
    def services(self) -> list:
        return self.data["services"]

    @property
    def log_file(self) -> str:
        return self.general["log_file"]

    @property
    def state_dir(self) -> str:
        return self.general["state_dir"]


def load_config(path: str | None = None) -> Config:
    path = path or os.environ.get("SYSGUARD_CONFIG", DEFAULT_CONFIG_PATH)
    if not os.path.exists(path):
        raise SystemExit(f"config not found: {path} (copy etc/config.example.toml)")
    with open(path, "rb") as fh:
        loaded = tomllib.load(fh)
    merged = _merge(_DEFAULTS, loaded)
    return Config(merged)
