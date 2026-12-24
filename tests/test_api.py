import pytest
from fastapi.testclient import TestClient

from outturn import api, db
from outturn.acquire import SHA


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "HOME", tmp_path)
    with db.connect() as con:
        con.executescript(db.SCHEMA)
        con.execute("INSERT INTO imports VALUES(?,'test','',0,'BRL')", (SHA,))
        con.execute("INSERT INTO orders VALUES('abc','customer','test','test')")
        con.execute("INSERT INTO payments VALUES('abc',1,'voucher',1,5)")
    with db.connect() as con:
        db.reconcile(con)
    return TestClient(api.app, headers={"x-outturn": "local"})


def test_review(client):
    url = "/api/records/abc"
    payload = {"note": "Checked source", "confirmed": False, "state": "Resolved", "version": 0}
    assert client.post(url + "/review", json=payload).status_code == 400
    payload["confirmed"] = True
    assert client.post(url + "/review", json=payload).status_code == 200
    assert client.post(url + "/review", json=payload).status_code == 409
    assert client.post("/api/runs").json()["number"] == 2
    assert client.get(url).json()["history"][0]["note"] == "Checked source"
    assert client.get("/api/records?state=Resolved&method=voucher").json()["count"] == 1


def test_input(client):
    assert client.get("/api/records?sort=id;drop").status_code == 400
    assert client.get("/api/records?q=%25").json()["count"] == 0
    assert client.get("/api/records?size=101").status_code == 422
    assert client.get("/api/records/unknown").status_code == 404
    assert client.post("/api/runs", headers={"Origin": "https://other.invalid"}).status_code == 403
    assert client.post("/api/runs", content="a" * 5000).status_code == 413
    assert client.get("/api/overview").json()["counts"] == [{"reason": "Missing items", "n": 1}]
