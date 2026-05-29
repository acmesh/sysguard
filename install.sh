#!/bin/sh
# sysguard remote installer — idempotent. Run as root on the Devuan (sysvinit) box.
#
#   scp -r sysguard <user>@<host>:/tmp/        # or use `make deploy`
#   ssh <user>@<host>
#   sudo sh /tmp/sysguard/install.sh
#
# Installs to /usr/local/sysguard, drops a cron.d job, and (optionally) maldet.
set -eu

PREFIX="/usr/local/sysguard"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_MALDET="${INSTALL_MALDET:-ask}"   # yes|no|ask

say() { printf '[sysguard-install] %s\n' "$1"; }

if [ "$(id -u)" -ne 0 ]; then
    echo "ERROR: must run as root (use sudo)." >&2
    exit 1
fi

# --- python 3.11+ check (tomllib) ---
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 not found. Install it: apt-get install python3" >&2
    exit 1
fi
PYV=$(python3 -c 'import sys;print("%d%02d"%sys.version_info[:2])')
if [ "$PYV" -lt 311 ]; then
    echo "ERROR: need Python 3.11+ (for tomllib). Found $(python3 --version)." >&2
    exit 1
fi

# --- layout ---
say "creating directories under $PREFIX"
mkdir -p "$PREFIX/sysguard" "$PREFIX/etc" "$PREFIX/var/log" "$PREFIX/var/baselines" "$PREFIX/bin"

say "copying package"
cp -a "$SRC_DIR/sysguard/." "$PREFIX/sysguard/"

# --- config: never clobber an existing one ---
if [ ! -f "$PREFIX/etc/config.toml" ]; then
    cp "$SRC_DIR/etc/config.example.toml" "$PREFIX/etc/config.toml"
    say "installed default config at $PREFIX/etc/config.toml (EDIT IT)"
else
    say "existing config kept; example at $PREFIX/etc/config.example.toml"
    cp "$SRC_DIR/etc/config.example.toml" "$PREFIX/etc/config.example.toml"
fi

# --- launcher (cd into $PREFIX so `python3 -m sysguard` finds the package) ---
printf '#!/bin/sh\ncd "%s" || exit 1\nexec python3 -m sysguard "$@"\n' "$PREFIX" > "$PREFIX/bin/sysguard"
chmod 0755 "$PREFIX/bin/sysguard"
ln -sf "$PREFIX/bin/sysguard" /usr/local/bin/sysguard

# detect mysql vs mariadb init script and hint
if [ ! -x /etc/init.d/mysql ] && [ -x /etc/init.d/mariadb ]; then
    say "NOTE: found /etc/init.d/mariadb (no mysql). Set init_name=\"mariadb\" in config."
fi

# --- maldet (Linux Malware Detect) ---
install_maldet() {
    if command -v maldet >/dev/null 2>&1; then
        say "maldet already installed"
        return 0
    fi
    say "installing maldet (Linux Malware Detect)"
    tmp=$(mktemp -d)
    if command -v wget >/dev/null 2>&1; then
        wget -q -O "$tmp/lmd.tar.gz" https://www.rfxn.com/downloads/maldetect-current.tar.gz || {
            say "WARN: maldet download failed; skipping (heuristics still work)"; rm -rf "$tmp"; return 0; }
    elif command -v curl >/dev/null 2>&1; then
        curl -fsSL -o "$tmp/lmd.tar.gz" https://www.rfxn.com/downloads/maldetect-current.tar.gz || {
            say "WARN: maldet download failed; skipping (heuristics still work)"; rm -rf "$tmp"; return 0; }
    else
        say "WARN: no wget/curl; skipping maldet"; rm -rf "$tmp"; return 0
    fi
    ( cd "$tmp" && tar xzf lmd.tar.gz && cd maldetect-* && sh install.sh ) \
        && say "maldet installed" \
        || say "WARN: maldet install script failed; heuristics still active"
    rm -rf "$tmp"
}

case "$INSTALL_MALDET" in
    yes) install_maldet ;;
    no)  say "skipping maldet (INSTALL_MALDET=no)" ;;
    *)   printf '[sysguard-install] install maldet now? [y/N] '; read ans
         case "$ans" in [yY]*) install_maldet ;; *) say "skipping maldet" ;; esac ;;
esac

# --- baselines (SUID + integrity) ---
say "building initial malware baselines"
"$PREFIX/bin/sysguard" baseline || say "WARN: baseline build failed (run later as root)"

# --- cron: */5 quick check, daily deep scan at 03:30 ---
CRON=/etc/cron.d/sysguard
say "installing cron jobs at $CRON"
cat > "$CRON" <<EOF
# sysguard — managed by install.sh
SHELL=/bin/sh
PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin
*/5 * * * * root /usr/local/bin/sysguard check >/dev/null 2>&1
30 3 * * *  root /usr/local/bin/sysguard deep  >/dev/null 2>&1
EOF
chmod 0644 "$CRON"

# Devuan: nudge cron to reload (sysvinit)
service cron reload >/dev/null 2>&1 || service cron restart >/dev/null 2>&1 || true

say "done."
say "Next:"
say "  1) edit  $PREFIX/etc/config.toml  (telegram token/chat_id, email_to, ports)"
say "  2) test:  sysguard test-notify"
say "  3) run :  sysguard check        (or wait for cron every 5 min)"
