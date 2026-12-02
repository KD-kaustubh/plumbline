import base64

import pytest
from conftest import ALPHA, plate, png
from starlette.testclient import TestClient

from plumbline import mcp_server, web
from plumbline.extract import FakeExtractor, sha256
from plumbline.ledger import Ledger


@pytest.fixture
def client(tmp_path, monkeypatch):
    fx = FakeExtractor({sha256(png(b"plate")): plate("ATC-0910-W", "CH-2")})
    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "_state", {"ledger": Ledger(tmp_path / "l.db"), "extractor": fx})
    return TestClient(web.app, base_url="http://127.0.0.1:8000")


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def test_project_lists_rooms(client):
    r = client.get("/api/project").json()
    assert r["name"] == "project_alpha"
    assert {"room_id": "L3-PR-02", "name": "Level 3 Plant Room", "level": "3"} in r["rooms"]


def test_check_round_trip_and_flags(client):
    r = client.post("/api/check", json={"images": [{"data": b64(png(b"plate")), "media_type": "image/png"}], "room_id": "L3-PR-02"})
    assert r.status_code == 200
    assert r.json()["verdicts"][0]["status"] == "WRONG_LOCATION"
    assert [f["status"] for f in client.get("/api/flags").json()] == ["WRONG_LOCATION"]


def test_rejects_bad_input(client):
    img = {"data": b64(png(b"plate")), "media_type": "image/png"}
    assert client.post("/api/check", json={"images": [img] * 7}).status_code == 400
    assert client.post("/api/check", json={"images": [{"data": b64(b"x"), "media_type": "text/html"}]}).status_code == 400
    assert client.post("/api/check", json={"images": [{"data": "%%%", "media_type": "image/png"}]}).status_code == 400
    assert client.post("/api/check", json={"images": []}).status_code == 400
    assert client.post("/api/check", content=b"not json", headers={"Content-Type": "application/json"}).status_code == 400


def test_ledger_lists_every_po_line_with_received(client):
    import base64 as _b
    from conftest import slip
    from plumbline.extract import FakeExtractor as _F, sha256 as _h
    from plumbline import mcp_server as _m
    _m._state["extractor"] = _F({_h(png(b"slip")): slip("PO-4473", [("VP-PDU300", 4, "2", None)])})
    client.post("/api/check", json={"images": [{"data": _b.b64encode(png(b"slip")).decode(), "media_type": "image/png"}]})
    rows = client.get("/api/ledger").json()
    assert len(rows) == 20
    l2 = next(r for r in rows if r["po_ref"] == "PO-4473#L2")
    assert l2 == {"po_ref": "PO-4473#L2", "model": "VP-PDU300", "description": "Power distribution unit 300 kVA",
                  "ordered": 6, "received": 4, "status": "SHORT"}


def test_app_deep_link_serves_page_and_api_404_stays_json(client, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>plumbline</html>")
    monkeypatch.setattr(web, "DIST", dist)
    c = TestClient(web.build_app(), base_url="http://127.0.0.1:8000")
    assert "plumbline" in c.get("/app/board").text
    assert c.get("/api/nope").status_code == 404


def test_checks_endpoint_lists_recent(client):
    import base64 as _b
    client.post("/api/check", json={"images": [{"data": _b.b64encode(png(b"plate")).decode(), "media_type": "image/png"}], "room_id": "L3-PR-02"})
    rows = client.get("/api/checks?limit=5").json()
    assert len(rows) == 1 and rows[0]["worst"] == "WRONG_LOCATION"
    assert client.get("/api/checks?limit=abc").status_code == 400
