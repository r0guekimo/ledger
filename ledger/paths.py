"""Where Ledger keeps its data, per OS.

Override with LEDGER_HOME (a directory) or LEDGER_DB (a full file path).
  Linux:   $XDG_DATA_HOME/ledger  (default ~/.local/share/ledger)
  macOS:   ~/Library/Application Support/Ledger
  Windows: %APPDATA%\\Ledger
"""
import os
import sys
from pathlib import Path


def data_dir() -> Path:
    env = os.environ.get("LEDGER_HOME")
    if env:
        return Path(env).expanduser()
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "Ledger"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Ledger"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "ledger"


def db_path() -> Path:
    env = os.environ.get("LEDGER_DB")
    return Path(env).expanduser() if env else data_dir() / "ledger.db"


def web_dir() -> Path:
    return Path(__file__).parent / "web"
