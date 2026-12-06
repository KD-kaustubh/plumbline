"""Two AI Pipe accounts, then Groq: order, reasons, no key leakage, safe failure."""

import urllib.error

import pytest
from conftest import ALPHA, plate, png

from plumbline.core import check_photos
from plumbline.extract import AIPipeExtractor, FallbackExtractor, GroqExtractor, make_extractor
from plumbline.ledger import Ledger

KEY1, KEY2, GROQ = "sk-primary-SECRET-1111", "sk-secondary-SECRET-2222", "gsk_groq-SECRET-3333"


def _reply(ex, cost=None):
    u = {"prompt_tokens": 1000, "completion_tokens": 100}
    if cost is not None:
        u["cost"] = cost
    return {"choices": [{"message": {"content": ex.model_dump_json()}}], "usage": u}


def _http(code):
    def post(url, headers, body):
        raise urllib.error.HTTPError(url, code, "err", {}, None)
    return post


def _ok(value, seen=None):
    def post(url, headers, body):
        if seen is not None:
            seen.append(headers["Authorization"])
        return _reply(plate(value))
    return post


def _chain(p1, p2, p3):
    return FallbackExtractor(AIPipeExtractor(token=KEY1, post=p1, account="primary"),
                             AIPipeExtractor(token=KEY2, post=p2, account="secondary"),
                             GroqExtractor(token=GROQ, post=p3))


def test_primary_success_uses_only_the_first_account():
    seen = []
    ex, usage = _chain(_ok("A1", seen), _ok("A2", seen), _ok("G"))(b"i", "image/jpeg")
    assert ex.model.value == "A1" and seen == [f"Bearer {KEY1}"]
    assert usage["account"] == "primary" and "fallback_from" not in usage


@pytest.mark.parametrize("code", [401, 402, 403, 429, 503])
def test_primary_failure_moves_to_the_secondary_account(code):
    seen = []
    ex, usage = _chain(_http(code), _ok("A2", seen), _ok("G"))(b"i", "image/jpeg")
    assert ex.model.value == "A2" and seen == [f"Bearer {KEY2}"]
    assert usage["provider"] == "aipipe" and usage["account"] == "secondary"
    assert usage["fallback_from"] == ["gpt-4.1-mini via aipipe primary"]
    assert usage["fallback_reasons"] == [f"HTTP {code}"]


def test_both_accounts_fail_then_groq_answers():
    def timeout(url, headers, body):
        raise TimeoutError("timed out")

    ex, usage = _chain(_http(429), timeout, _ok("G"))(b"i", "image/jpeg")
    assert ex.model.value == "G" and usage["provider"] == "groq"
    assert usage["fallback_from"] == ["gpt-4.1-mini via aipipe primary", "gpt-4.1-mini via aipipe secondary"]
    assert usage["fallback_reasons"] == ["HTTP 429", "timeout"]


def test_malformed_request_skips_the_other_aipipe_account():
    seen = []
    ex, usage = _chain(_http(400), _ok("A2", seen), _ok("G"))(b"i", "image/jpeg")
    assert seen == [] and ex.model.value == "G"  # the same body would fail on account 2 too
    assert usage["fallback_reasons"] == ["HTTP 400"]


def test_all_providers_fail_raises_and_never_invents_a_result(tmp_path):
    lg = Ledger(tmp_path / "l.db")
    with pytest.raises(urllib.error.HTTPError):
        check_photos([(png(b"z"), "image/png")], "L4-PR-01", ALPHA, lg, _chain(_http(401), _http(429), _http(503)))
    assert lg.recent_checks(10) == []


def test_unusable_replies_from_every_provider_end_in_review_not_pass(tmp_path):
    bad = lambda u, h, b: {"choices": [{"message": {"content": "not json"}}], "usage": {}}
    r = check_photos([(png(b"y"), "image/png")], "L4-PR-01", ALPHA, Ledger(tmp_path / "l.db"), _chain(bad, bad, bad))
    assert r.calls[0].refused and all(v.status != "MATCH" for v in r.verdicts)


def test_result_records_account_reasons_and_keeps_unknown_cost_null(tmp_path):
    r = check_photos([(png(b"x"), "image/png")], "L4-PR-01", ALPHA, Ledger(tmp_path / "l.db"),
                     _chain(_http(401), _http(429), _ok("ATC-0910-W")))
    c = r.calls[0]
    assert c.provider == "groq" and c.account is None and c.fallback_reasons == ["HTTP 401", "HTTP 429"]
    assert c.cost_usd is None and c.duration_ms is not None  # Groq is unpriced: unknown, not $0
    dumped = r.model_dump_json()
    assert not any(k in dumped for k in (KEY1, KEY2, GROQ))


def test_web_error_response_hides_keys(monkeypatch, tmp_path):
    import base64

    from starlette.testclient import TestClient

    from plumbline import mcp_server, web

    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "LEDGER", tmp_path / "l.db")
    monkeypatch.setattr(mcp_server, "_state", {"extractor": _chain(_http(401), _http(429), _http(503))})
    body = {"images": [{"data": base64.b64encode(png(b"w")).decode(), "media_type": "image/png"}], "room_id": "L4-PR-01"}
    resp = TestClient(web.app, base_url="http://127.0.0.1").post("/api/check", json=body)
    assert resp.status_code == 502
    assert not any(k in resp.text for k in (KEY1, KEY2, GROQ))


def _env(monkeypatch, **kv):
    for k in ("AIPIPE_API_KEY", "AIPIPE_TOKEN", "AIPIPE_API_KEY_SECONDARY", "GROQ_API_KEY", "PLUMBLINE_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PLUMBLINE_PROVIDER", "aipipe")
    for k, v in kv.items():
        monkeypatch.setenv(k, v)


def test_make_extractor_builds_primary_secondary_groq(monkeypatch):
    _env(monkeypatch, AIPIPE_API_KEY=KEY1, AIPIPE_API_KEY_SECONDARY=KEY2, GROQ_API_KEY=GROQ)
    fb = make_extractor()
    a, b, g = fb.extractors
    assert (a.token, a.account, b.token, b.account) == (KEY1, "primary", KEY2, "secondary")
    assert isinstance(g, GroqExtractor) and fb.provider == "aipipe"


def test_make_extractor_keeps_the_old_aipipe_token_name(monkeypatch):
    _env(monkeypatch, AIPIPE_TOKEN=KEY1)
    ex = make_extractor()
    assert isinstance(ex, AIPipeExtractor) and ex.token == KEY1 and ex.account is None


def test_make_extractor_ignores_a_secondary_equal_to_the_primary(monkeypatch):
    _env(monkeypatch, AIPIPE_TOKEN=KEY1, AIPIPE_API_KEY_SECONDARY=KEY1)
    assert isinstance(make_extractor(), AIPipeExtractor)


def test_rate_limited_account_retries_once_then_hands_off(monkeypatch):
    import io

    from plumbline import extract

    calls, slept = [], []

    def fake_urlopen(req, timeout):
        calls.append(req.headers["Authorization"])
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"retry-after": "3"}, io.BytesIO(b""))

    monkeypatch.setattr(extract.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(extract.time, "sleep", slept.append)
    _env(monkeypatch, AIPIPE_API_KEY=KEY1, AIPIPE_API_KEY_SECONDARY=KEY2)
    with pytest.raises(urllib.error.HTTPError):
        make_extractor()(b"i", "image/jpeg")
    # two tries on account 1 (it has a successor), four on account 2 (last in the chain, as before)
    assert calls == [f"Bearer {KEY1}"] * 2 + [f"Bearer {KEY2}"] * 4 and slept == [3.0] * 4
