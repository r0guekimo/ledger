import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("LEDGER_DB", str(tmp_path / "t.db"))
    from ledger.api import app
    with TestClient(app) as c:
        yield c


def mk(client, name="example.com"):
    return client.post("/targets", json={"name": name, "scope": "*." + name}).json()


def test_health_and_root(client):
    h = client.get("/health").json()
    assert h["status"] == "ok" and h["app"] == "ledger"
    assert client.get("/", follow_redirects=False).status_code in (302, 307)
    assert client.get("/ui/").status_code == 200


def test_target_crud_and_duplicate(client):
    t = mk(client)
    assert client.post("/targets", json={"name": "example.com"}).status_code == 400
    assert client.put(f"/targets/{t['id']}", json={}).status_code == 400
    assert client.put(f"/targets/{t['id']}", json={"scope": "x"}).json()["scope"] == "x"
    assert client.get("/targets/999").status_code == 404
    assert client.delete(f"/targets/{t['id']}").status_code == 204
    assert client.get("/targets").json() == []


def test_missing_target_is_404_not_500(client):
    assert client.post("/targets/42/subdomains", json={"url": "a.b"}).status_code == 404
    assert client.post("/targets/42/findings", json={"title": "x"}).status_code == 404
    assert client.post("/targets/42/alerts", json={"message": "x"}).status_code == 404
    assert client.put("/targets/42/note", json={"content": "x"}).status_code == 404
    assert client.put("/subdomains/42", json={"status_code": 200}).status_code == 404
    assert client.put("/findings/42", json={"status": "confirmed"}).status_code == 404
    assert client.put("/alerts/42/read").status_code == 404


def test_notes_upsert_and_sub_level(client):
    t = mk(client)["id"]
    s = client.post(f"/targets/{t}/subdomains", json={"url": "app.example.com"}).json()["id"]
    client.put(f"/targets/{t}/note", json={"content": "one"})
    client.put(f"/targets/{t}/note", json={"content": "two"})
    client.put(f"/targets/{t}/note", json={"content": "sub", "subdomain_id": s})
    assert client.get(f"/targets/{t}/note").json()["content"] == "two"
    assert client.get(f"/targets/{t}/note", params={"subdomain_id": s}).json()["content"] == "sub"


def test_subdomain_notable_toggle(client):
    t = mk(client)["id"]
    s = client.post(f"/targets/{t}/subdomains", json={"url": "a.example.com", "status_code": 403}).json()["id"]
    assert client.put(f"/subdomains/{s}", json={"is_notable": True}).json()["is_notable"] == 1
    assert client.put(f"/subdomains/{s}", json={"is_notable": False}).json()["is_notable"] == 0


def test_findings_alerts_sessions_summary(client):
    t = mk(client)["id"]
    f = client.post(f"/targets/{t}/findings", json={"severity": "high", "title": "IDOR"}).json()
    assert client.put(f"/findings/{f['id']}", json={"status": "confirmed"}).json()["status"] == "confirmed"
    assert len(client.get(f"/targets/{t}/findings", params={"status": "lead"}).json()) == 0
    a = client.post(f"/targets/{t}/alerts", json={"type": "status_changed", "message": "403 -> 200"}).json()
    assert len(client.get("/alerts", params={"unread": True}).json()) == 1
    client.put(f"/alerts/{a['id']}/read")
    assert client.get("/alerts", params={"unread": True}).json() == []
    client.post(f"/targets/{t}/sessions", json={"name": "s1"})
    summ = client.get(f"/targets/{t}/summary").json()
    assert summ["findings"][0]["title"] == "IDOR" and summ["unread_alerts"] == []


def test_foreign_host_header_rejected(client):
    assert client.get("/health", headers={"host": "evil.example"}).status_code == 400


def test_no_cors_headers(client):
    r = client.get("/targets", headers={"origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers
