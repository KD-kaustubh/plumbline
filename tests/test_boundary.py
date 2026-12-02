"""Trust boundary: image validation, the shared API key, and the safe-start rules."""

import base64

import pytest
from conftest import ALPHA, PNG_SIG, plate, png
from starlette.testclient import TestClient

from plumbline import mcp_server, web
from plumbline.extract import FakeExtractor, sha256
from plumbline.images import ImageError, MAX_BYTES, check_bytes, decode_b64, sniff
from plumbline.ledger import Ledger


@pytest.mark.parametrize("data, kind", [
    (b"\xff\xd8\xff\xe0rest", "image/jpeg"), (PNG_SIG + b"x", "image/png"),
    (b"GIF89a....", "image/gif"), (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
    (b"<html>", None), (b"", None),
])
def test_sniff_reads_the_bytes(data, kind):
    assert sniff(data) == kind


def test_type_comes_from_bytes_not_label():
    assert check_bytes(PNG_SIG + b"x", "image/jpeg") == (PNG_SIG + b"x", "image/png")


@pytest.mark.parametrize("call, msg", [
    (lambda: decode_b64("%%%"), "invalid base64"),
    (lambda: decode_b64(None), "missing its base64"),
    (lambda: decode_b64(base64.b64encode(b"hello").decode()), "not a JPEG"),
    (lambda: decode_b64(base64.b64encode(PNG_SIG).decode(), "application/pdf"), "must be JPEG"),
    (lambda: check_bytes(PNG_SIG + b"\0" * MAX_BYTES), "under 10 MB"),
    (lambda: decode_b64("A" * (MAX_BYTES * 2)), "under 10 MB"),
])
def test_bad_images_rejected_with_clear_message(call, msg):
    with pytest.raises(ImageError, match=msg):
        call()


@pytest.fixture
def setup(tmp_path, monkeypatch):
    fx = FakeExtractor({sha256(png(b"plate")): plate("ATC-0910-W", "CH-2")})
    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "_state", {"ledger": Ledger(tmp_path / "l.db"), "extractor": fx})
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>plumbline</html>")
    monkeypatch.setattr(web, "DIST", dist)
    return fx


def test_api_key_guards_every_api_route_but_not_pages(setup):
    c = TestClient(web.build_app(key="s3cret"), base_url="http://127.0.0.1:8000")
    for path in ("/api/project", "/api/flags", "/api/ledger", "/api/checks"):
        r = c.get(path)
        assert r.status_code == 401 and "s3cret" not in r.text
    body = {"images": [{"data": base64.b64encode(png(b"plate")).decode(), "media_type": "image/png"}]}
    assert c.post("/api/check", json=body).status_code == 401
    assert setup.calls == 0  # no model spend without the key
    assert c.get("/api/project", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert c.get("/api/project", headers={"Authorization": "Bearer s3cret"}).status_code == 200
    assert c.get("/api/project", headers={"X-Plumbline-Key": "s3cret"}).status_code == 200
    assert c.post("/api/check", json=body, headers={"Authorization": "Bearer s3cret"}).status_code == 200
    assert "plumbline" in c.get("/app/board").text  # the page itself holds no data


def test_without_a_key_tunnelled_requests_are_refused(setup):
    c = TestClient(web.build_app(key=None), base_url="http://127.0.0.1:8000")
    assert c.get("/api/project").status_code == 200  # local use stays convenient
    for h in ({"X-Forwarded-For": "1.2.3.4"}, {"CF-Connecting-IP": "1.2.3.4"}, {"Forwarded": "for=1.2.3.4"}):
        r = c.get("/api/checks", headers=h)
        assert r.status_code == 403 and "PLUMBLINE_API_KEY" in r.json()["error"]


def test_web_refuses_to_listen_on_the_network_without_a_key(monkeypatch):
    monkeypatch.delenv("PLUMBLINE_API_KEY", raising=False)
    monkeypatch.setenv("PLUMBLINE_HOST", "0.0.0.0")
    with pytest.raises(SystemExit) as e:
        web.main()
    assert "PLUMBLINE_API_KEY" in str(e.value)


def test_web_check_rejects_non_image_bytes(setup):
    c = TestClient(web.build_app(key=None), base_url="http://127.0.0.1:8000")
    r = c.post("/api/check", json={"images": [{"data": base64.b64encode(b"MZ\x90\x00exe").decode(), "media_type": "image/png"}]})
    assert r.status_code == 400 and "not a JPEG" in r.json()["error"]


def test_cross_site_requests_cannot_drive_the_open_local_api(setup):
    """No key (laptop mode): a web page the user visits must not run checks or read history through the browser."""
    c = TestClient(web.build_app(key=None), base_url="http://127.0.0.1:8000")
    body = '{"images": [{"data": "%s", "media_type": "image/png"}]}' % base64.b64encode(png(b"plate")).decode()
    # a cross-site form/fetch can send text/plain without a CORS preflight; it must not reach the model
    r = c.post("/api/check", content=body, headers={"Content-Type": "text/plain"})
    assert r.status_code == 415 and setup.calls == 0
    # DNS rebinding: the page's own host name points at 127.0.0.1; the Host header gives it away
    for path in ("/api/checks", "/api/project"):
        assert c.get(path, headers={"Host": "attacker.example:8000"}).status_code == 403
    assert c.get("/api/checks", headers={"Host": "localhost:5173"}).status_code == 200  # Vite dev proxy
    assert c.post("/api/check", content=body, headers={"Content-Type": "application/json"}).status_code == 200


def test_missing_provider_key_is_a_clear_503_not_a_crash(tmp_path, monkeypatch):
    """Fresh setup with no provider credentials: the check must say what to set, not answer 500."""
    for k in ("PLUMBLINE_PROVIDER", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "AIPIPE_TOKEN", "GROQ_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "_state", {"ledger": Ledger(tmp_path / "l.db")})
    c = TestClient(web.build_app(key=None), base_url="http://127.0.0.1:8000")
    body = {"images": [{"data": base64.b64encode(png(b"plate")).decode(), "media_type": "image/png"}]}
    r = c.post("/api/check", json=body)
    assert r.status_code == 503 and "ANTHROPIC_API_KEY" in r.json()["error"]
