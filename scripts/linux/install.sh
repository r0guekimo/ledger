#!/usr/bin/env bash
# Ledger installer for Linux (works on macOS too).
#   ./install.sh                 install `lgr`
#   ./install.sh --service       also enable the background systemd user service
#   ./install.sh --skills        also install agent skills (Claude Code + Antigravity)
#   ./install.sh --uninstall     remove the install (your data in ~/.local/share/ledger is kept)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/ledger-app"
BIN_DIR="$HOME/.local/bin"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SERVICE=0; SKILLS=0; UNINSTALL=0
for a in "$@"; do case "$a" in
  --service) SERVICE=1;; --skills) SKILLS=1;; --uninstall) UNINSTALL=1;;
  -h|--help) sed -n '2,7p' "$0"; exit 0;;
  *) echo "unknown option: $a" >&2; exit 2;; esac; done

if [ "$UNINSTALL" = 1 ]; then
  systemctl --user disable --now ledger 2>/dev/null || true
  rm -f "$UNIT_DIR/ledger.service" "$BIN_DIR/lgr"; rm -rf "$APP_DIR"
  echo "Removed. Data kept at: ${XDG_DATA_HOME:-$HOME/.local/share}/ledger"; exit 0
fi

PY="$(command -v python3 || true)"
[ -n "$PY" ] || { echo "python3 not found. Install it (e.g. sudo apt install python3 python3-venv)." >&2; exit 1; }
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Python 3.10+ required." >&2; exit 1; }

# Source: a wheel next to this script (release tarball) or the repo root (git checkout).
SRC="$(ls "$HERE"/ledger_recon-*.whl 2>/dev/null | head -n1 || true)"
[ -n "$SRC" ] || SRC="$HERE/../.."

echo "[ledger] creating venv in $APP_DIR"
"$PY" -m venv "$APP_DIR" 2>/dev/null || { echo "venv module missing. On Debian/Ubuntu/Kali: sudo apt install python3-venv" >&2; exit 1; }
"$APP_DIR/bin/pip" install -q --upgrade pip
"$APP_DIR/bin/pip" install -q "$SRC"

mkdir -p "$BIN_DIR"; ln -sf "$APP_DIR/bin/lgr" "$BIN_DIR/lgr"
echo "[ledger] installed: $BIN_DIR/lgr  ($("$BIN_DIR/lgr" --version))"
case ":$PATH:" in *":$BIN_DIR:"*) ;; *) echo "[ledger] NOTE: add to PATH ->  export PATH=\"$BIN_DIR:\$PATH\"";; esac

if [ "$SERVICE" = 1 ]; then
  if [ "$(id -u)" = 0 ]; then
    echo "[ledger] --service installs a *user* service: re-run without sudo/root. Skipping service." >&2
  elif ! systemctl --user show-environment >/dev/null 2>&1; then
    echo "[ledger] No systemd user session here (WSL without systemd, a container, or a non-systemd distro). Skipping service." >&2
    echo "         WSL fix: put '[boot]' and 'systemd=true' in /etc/wsl.conf, run 'wsl --shutdown' in Windows, reopen." >&2
    echo "         Or just run it in a terminal:  lgr serve" >&2
  else
    mkdir -p "$UNIT_DIR"
    UNIT_SRC="$HERE/ledger.service"; [ -f "$UNIT_SRC" ] || UNIT_SRC="$HERE/../../packaging/ledger.service"
    cp "$UNIT_SRC" "$UNIT_DIR/ledger.service"
    systemctl --user daemon-reload && systemctl --user enable --now ledger
    echo "[ledger] service running. Status: systemctl --user status ledger   Logs: journalctl --user -u ledger -f"
  fi
fi
if [ "$SKILLS" = 1 ]; then "$BIN_DIR/lgr" install-skill --agent both; fi

echo "[ledger] done. Start with:  lgr serve   then open http://127.0.0.1:8000/ui/"
