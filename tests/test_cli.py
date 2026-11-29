import sqlite3
from click.testing import CliRunner
from ledger.cli import cli


def test_db_path_and_import_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("LEDGER_DB", str(tmp_path / "new.db"))
    legacy = tmp_path / "bb_mapper.db"
    c = sqlite3.connect(legacy)
    c.execute("CREATE TABLE targets (id INTEGER PRIMARY KEY, name TEXT)")
    c.execute("INSERT INTO targets (name) VALUES ('old-target')")
    c.commit(); c.close()

    r = CliRunner()
    assert str(tmp_path / "new.db") in r.invoke(cli, ["db", "path"]).output
    assert r.invoke(cli, ["db", "import", str(legacy)]).exit_code == 0
    n = sqlite3.connect(tmp_path / "new.db").execute("SELECT name FROM targets").fetchone()[0]
    assert n == "old-target"
    # refuses to clobber non-empty DB without --force
    assert r.invoke(cli, ["db", "import", str(legacy)]).exit_code == 1
    assert r.invoke(cli, ["db", "import", str(legacy), "--force"]).exit_code == 0


def test_install_skill_custom_dir(tmp_path):
    r = CliRunner().invoke(cli, ["install-skill", "--dir", str(tmp_path)])
    assert r.exit_code == 0
    assert (tmp_path / "ledger" / "SKILL.md").exists()
    assert (tmp_path / "ledger-debug" / "SKILL.md").exists()


def test_unreachable_server_message(monkeypatch):
    import ledger.cli as m
    monkeypatch.setattr(m, "API", "http://127.0.0.1:1")
    r = CliRunner().invoke(cli, ["target", "list"])
    assert r.exit_code == 1 and "lgr serve" in r.output


def test_install_skill_overwrites_readonly_file(tmp_path):
    import os, stat
    old = tmp_path / "ledger" / "SKILL.md"
    old.parent.mkdir(parents=True)
    old.write_text("old v1 skill", encoding="utf-8")
    os.chmod(old, stat.S_IREAD)  # read-only, like the Windows failure
    r = CliRunner().invoke(cli, ["install-skill", "--dir", str(tmp_path)])
    assert r.exit_code == 0, r.output
    assert "lgr" in old.read_text(encoding="utf-8")
