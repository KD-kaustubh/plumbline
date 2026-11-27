import base64

import pytest
from conftest import ALPHA, plate
from starlette.testclient import TestClient

from plumbline import mcp_server, web
from plumbline.extract import FakeExtractor, sha256
from plumbline.ledger import Ledger


@pytest.fixture
def client(tmp_path, monkeypatch):
    fx = FakeExtractor({sha256(b"plate"): plate("ATC-0910-W", "CH-2")})
    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "_state", {"ledger": Ledger(tmp_path / "l.db"), "extractor": fx})
    return TestClient(web.app)


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def test_project_lists_rooms(client):
    r = client.get("/api/project").json()
    assert r["name"] == "project_alpha"
    assert {"room_id": "L3-PR-02", "name": "Level 3 Plant Room", "level": "3"} in r["rooms"]


def test_check_round_trip_and_flags(client):
    r = client.post("/api/check", json={"images": [{"data": b64(b"plate"), "media_type": "image/jpeg"}], "room_id": "L3-PR-02"})
    assert r.status_code == 200
    assert r.json()["verdicts"][0]["status"] == "WRONG_LOCATION"
    assert [f["status"] for f in client.get("/api/flags").json()] == ["WRONG_LOCATION"]


def test_rejects_bad_input(client):
    img = {"data": b64(b"plate"), "media_type": "image/jpeg"}
    assert client.post("/api/check", json={"images": [img] * 7}).status_code == 400
    assert client.post("/api/check", json={"images": [{"data": b64(b"x"), "media_type": "text/html"}]}).status_code == 400
    assert client.post("/api/check", json={"images": [{"data": "%%%", "media_type": "image/png"}]}).status_code == 400
    assert client.post("/api/check", json={"images": []}).status_code == 400
    assert client.post("/api/check", content=b"not json").status_code == 400
