# sysguard

A lightweight, dependency-free service monitor, listening-port auditor and malware
scanner for **Devuan / sysvinit** servers. It checks that your services are alive and
their ports are listening, audits for unexpected open ports, runs malware heuristics
(plus an optional Linux Malware Detect scan), restarts blocked services with a sane
cooldown, and notifies you by email, Telegram and a local status file.

## Features

- **Service health** — for each service, confirms the process is running *and* its
  expected port is listening; a process that's up but not listening is treated as blocked.
- **Auto-restart** — restarts down/blocked services via `service <name> restart`
  (`/etc/init.d` fallback) with a per-service **cooldown** and a bounded **retry budget**
  so a crash-looping service is not hammered.
- **Port audit** — snapshots listening sockets with `ss` (or `netstat`) and alerts on any
  port not in your allowlist — the lightweight "portscan" signal for intrusions.
- **Malware heuristics** — flags new SUID/SGID binaries, world-writable files in web
  roots, and integrity changes to cron/init.d/rc files against a trusted baseline.
- **maldet integration** — optional deep scan of web roots with Linux Malware Detect.
- **Notifications** — local-MTA email, Telegram (stdlib only), and a `status.json` + log.
  Push channels fire only at/above a configurable severity threshold.
- **No third-party Python packages** — pure stdlib (uses `tomllib`, requires Python 3.11+).

## Stack / prerequisites

- Devuan (or any sysvinit Linux) with `service` / `/etc/init.d` scripts
- **Python 3.11+** (for `tomllib`)
- `ss` (iproute2) or `netstat` (net-tools)
- A working local MTA for email (sendmail interface), optional
- `wget`/`curl` if you want the installer to fetch maldet, optional

## Getting started

### Deploy from your workstation

```sh
# rsync the package to the server and run the installer (needs sudo there)
make deploy HOST=<user>@<your-server>
```

Or manually:

```sh
make tarball
scp sysguard.tar.gz <user>@<your-server>:/tmp/
ssh <user>@<your-server>
cd /tmp && tar xzf sysguard.tar.gz && sudo sh sysguard/install.sh
```

The installer is idempotent. It installs to `/usr/local/sysguard`, creates the
`sysguard` command, builds malware baselines, optionally installs maldet, and adds
`/etc/cron.d/sysguard` (quick check every 5 min, deep scan daily at 03:30).

To install maldet non-interactively: `INSTALL_MALDET=yes sudo -E sh install.sh`
(or `INSTALL_MALDET=no` to skip).

## Configuration

Edit `/usr/local/sysguard/etc/config.toml` (created from `config.example.toml`):

- `[notify]` — set `email_to`; for Telegram set `telegram_enabled = true` plus
  `telegram_bot_token` (from @BotFather) and `telegram_chat_id`. `min_push_severity`
  controls how noisy push channels are (`info` | `warning` | `critical`).
- `[ports] allow` — the listening-port allowlist; anything else triggers an alert.
- `[restart]` — `cooldown_sec`, `max_retries`, `retry_window_sec`.
- `[malware]` — `scan_paths` (web roots), `watch_paths` (integrity baseline),
  `maldet_enabled`.
- `[[services]]` blocks — one per monitored service. Adjust `init_name`
  (e.g. `mysql` vs `mariadb`), `ports`, and the `process_match` regex.

Config is re-read every cycle — no daemon to restart after edits.

## Usage

```sh
sysguard check         # quick cycle: services + ports + light heuristics (+restarts)
sysguard deep          # full cycle incl. maldet + SUID/integrity comparison
sysguard scan          # malware scan only, no restarts
sysguard baseline      # (re)build SUID + integrity baselines (run after intended changes)
sysguard status        # print the last report from status.json
sysguard test-notify   # send a test message to all enabled channels
```

Run `sysguard baseline` again any time you intentionally change SUID binaries or
cron/init.d files, otherwise those changes will be reported as suspicious.

## Project layout

```
sysguard/            Python package (checks, actions, notify, runner, cli)
etc/config.example.toml   sample configuration
install.sh           idempotent remote installer
Makefile             deploy / tarball / check helpers
```

## Files on the server

- code:      `/usr/local/sysguard/sysguard/`
- config:    `/usr/local/sysguard/etc/config.toml`
- state:     `/usr/local/sysguard/var/` (`status.json`, `restart_state.json`, `baselines/`)
- log:       `/usr/local/sysguard/var/log/sysguard.log`
- cron:      `/etc/cron.d/sysguard`
- command:   `/usr/local/bin/sysguard`

## License

Copyleft 🄯 2026 acme@dyne.org, Rome

This program is free software: you can redistribute it and/or modify it under the terms of the GNU Affero General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.  This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU Affero General Public License for more details.  You should have received a copy of the GNU Affero General Public License along with this program.  If not, see <http://www.gnu.org/licenses/>.
