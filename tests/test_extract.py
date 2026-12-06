from types import SimpleNamespace

from conftest import plate

from plumbline.extract import ClaudeExtractor, cost_usd


class StubClient:
    def __init__(self, stop_reason, parsed):
        self.sent = None
        resp = SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed, model="claude-opus-5-5",
                               usage=SimpleNamespace(input_tokens=1500, output_tokens=400))
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=lambda **kw: (setattr(self, "sent", kw), resp)[1]))


def test_refusal_returns_unknown_extraction():
    ex, usage = ClaudeExtractor(client=StubClient("refusal", None))(b"x", "image/jpeg")
    assert ex.doc_type == "unknown" and usage["input_tokens"] == 1500


def test_request_shape_and_cost():
    c = StubClient("end_turn", plate("ATC-0910-W"))
    ex, usage = ClaudeExtractor(client=c)(b"x", "image/png")
    assert ex.model.value == "ATC-0910-W"
    assert c.sent["model"] == "claude-opus-5-5" and c.sent["fallbacks"] == "default"
    assert c.sent["messages"][0]["content"][0]["source"]["media_type"] == "image/png"
    assert abs(cost_usd(usage) - (1500 * 4 + 400 * 20) / 1e6) < 1e-12


def test_unknown_served_model_priced_as_requested():
    usage = {"input_tokens": 1000, "output_tokens": 0, "model": "claude-opus-4-8", "requested_model": "claude-opus-5-5"}
    assert cost_usd(usage) == 1000 * 4 / 1e6


def test_refusal_is_marked():
    _, usage = ClaudeExtractor(client=StubClient("refusal", None))(b"x", "image/jpeg")
    assert usage["refused"] is True


def test_aipipe_request_shape_parse_and_cost():
    from plumbline.extract import AIPipeExtractor

    sent = {}

    def post(url, headers, body):
        sent.update(url=url, headers=headers, body=body)
        return {"model": "anthropic/claude-haiku-5.5",
                "choices": [{"finish_reason": "stop", "message": {"content": plate("ATC-0910-W").model_dump_json()}}],
                "usage": {"prompt_tokens": 2000, "completion_tokens": 500, "cost": 0.00045}}

    ex, usage = AIPipeExtractor(model="anthropic/claude-haiku-5.5", token="t", post=post)(b"img", "image/png")
    assert ex.model.value == "ATC-0910-W"
    assert sent["url"].startswith("https://aipipe.org/openrouter/v1/")
    assert sent["body"]["usage"] == {"include": True}
    assert sent["headers"]["Authorization"] == "Bearer t" and "User-Agent" in sent["headers"]
    assert sent["body"]["model"] == "anthropic/claude-haiku-5.5"
    assert sent["body"]["response_format"]["type"] == "json_schema"
    img_part = sent["body"]["messages"][1]["content"][0]
    assert img_part["image_url"]["url"].startswith("data:image/png;base64,")
    assert cost_usd(usage) == 0.00045


def test_aipipe_bad_json_is_refused_not_crash():
    from plumbline.extract import AIPipeExtractor

    def post(url, headers, body):
        return {"model": "m", "choices": [{"finish_reason": "stop", "message": {"content": "not json"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 2}}

    ex, usage = AIPipeExtractor(token="t", post=post)(b"img", "image/jpeg")
    assert ex.doc_type == "unknown" and usage["refused"] is True


def test_make_extractor_picks_provider(monkeypatch):
    from plumbline.extract import AIPipeExtractor, make_extractor

    monkeypatch.setenv("PLUMBLINE_PROVIDER", "aipipe")
    monkeypatch.setenv("AIPIPE_TOKEN", "t")
    assert isinstance(make_extractor(), AIPipeExtractor)


def test_aipipe_plain_model_uses_openai_route_without_openrouter_fields():
    from plumbline.extract import AIPipeExtractor

    sent = {}

    def post(url, headers, body):
        sent.update(url=url, body=body)
        return {"model": "gpt-4.1-mini-2025-04-14", "choices": [{"message": {"content": plate("X").model_dump_json()}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 100}}

    ex, usage = AIPipeExtractor(token="t", post=post)(b"img", "image/jpeg")
    assert sent["url"] == "https://aipipe.org/openai/v1/chat/completions"
    assert sent["body"]["model"] == "gpt-4.1-mini" and "usage" not in sent["body"]
    assert abs(cost_usd(usage) - (1000 * 0.40 + 100 * 1.60) / 1e6) < 1e-12


def test_aipipe_reply_missing_non_applicable_fields_still_parses():
    import json as _json

    from plumbline.extract import AIPipeExtractor

    full = _json.loads(plate("OT-2500-DRY", "XFMR-1").model_dump_json())
    for k in ("po_ref", "room_id", "lines", "serial"):
        full.pop(k)

    def post(url, headers, body):
        return {"choices": [{"message": {"content": _json.dumps(full)}}], "usage": {}}

    ex, usage = AIPipeExtractor(token="t", post=post)(b"img", "image/png")
    assert ex.model.value == "OT-2500-DRY" and ex.tag.value == "XFMR-1"
    assert ex.po_ref.value is None and ex.lines == [] and "refused" not in usage


def _reply(ex, cost=None):
    u = {"prompt_tokens": 1000, "completion_tokens": 100}
    if cost is not None:
        u["cost"] = cost
    return {"choices": [{"message": {"content": ex.model_dump_json()}}], "usage": u}


def test_groq_request_shape():
    from plumbline.extract import GroqExtractor

    sent = {}

    def post(url, headers, body):
        sent.update(url=url, headers=headers, body=body)
        return _reply(plate("MS 711-2"))

    ex, usage = GroqExtractor(token="g", post=post)(b"img", "image/jpeg")
    assert ex.model.value == "MS 711-2"
    assert sent["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert sent["headers"]["Authorization"] == "Bearer g"
    assert sent["body"]["response_format"]["type"] == "json_schema"


def test_fallback_on_network_error_uses_next_provider():
    import urllib.error

    from plumbline.extract import AIPipeExtractor, FallbackExtractor, GroqExtractor

    def down(url, headers, body):
        raise urllib.error.HTTPError(url, 402, "Payment Required", {}, None)

    fb = FallbackExtractor(AIPipeExtractor(token="a", post=down),
                           GroqExtractor(token="g", post=lambda u, h, b: _reply(plate("NKT 115-4"))))
    ex, usage = fb(b"img", "image/jpeg")
    assert ex.model.value == "NKT 115-4"
    assert usage["model"] == GroqExtractor.DEFAULT_MODEL and usage["fallback_from"] == ["gpt-4.1-mini"]


def test_fallback_after_unparseable_reply_counts_both_costs():
    from plumbline.extract import AIPipeExtractor, FallbackExtractor, GroqExtractor

    bad = lambda u, h, b: {"choices": [{"message": {"content": "not json"}}], "usage": {"prompt_tokens": 1000, "completion_tokens": 0}}
    fb = FallbackExtractor(AIPipeExtractor(token="a", post=bad),
                           GroqExtractor(token="g", post=lambda u, h, b: _reply(plate("X1"), cost=0.0002)))
    ex, usage = fb(b"img", "image/jpeg")
    assert ex.model.value == "X1" and "refused" not in usage
    assert abs(cost_usd(usage) - (1000 * 0.40 / 1e6 + 0.0002)) < 1e-12


def test_all_providers_fail_raises_last_error():
    import urllib.error

    import pytest

    from plumbline.extract import AIPipeExtractor, FallbackExtractor, GroqExtractor

    def down(url, headers, body):
        raise urllib.error.URLError("offline")

    with pytest.raises(urllib.error.URLError):
        FallbackExtractor(AIPipeExtractor(token="a", post=down), GroqExtractor(token="g", post=down))(b"i", "image/jpeg")


def test_make_extractor_adds_groq_fallback(monkeypatch):
    from plumbline.extract import FallbackExtractor, GroqExtractor, make_extractor

    monkeypatch.setenv("PLUMBLINE_PROVIDER", "aipipe")
    monkeypatch.setenv("AIPIPE_TOKEN", "a")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    fb = make_extractor()
    assert isinstance(fb, FallbackExtractor) and isinstance(fb.extractors[1], GroqExtractor)
    monkeypatch.delenv("GROQ_API_KEY")
    assert not isinstance(make_extractor(), FallbackExtractor)


def test_post_json_waits_and_retries_on_429(monkeypatch):
    import io
    import json as _json
    import urllib.error

    from plumbline import extract

    calls, slept = [], []

    def fake_urlopen(req, timeout):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"retry-after": "2"}, io.BytesIO(b""))
        return io.BytesIO(_json.dumps({"ok": True}).encode())

    monkeypatch.setattr(extract.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(extract.time, "sleep", slept.append)
    assert extract._post_json("https://x", {}, {}) == {"ok": True}
    assert len(calls) == 3 and slept == [2.0, 2.0]


def test_mcp_server_starts_without_loading_the_anthropic_sdk():
    # the SDK takes ~20 s to import on some Windows machines, past Claude Code's 30 s MCP connect timeout
    import subprocess
    import sys

    code = "import sys, plumbline.mcp_server, plumbline.web; print('anthropic' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "False"


def test_anthropic_sdk_error_still_falls_back():
    import anthropic

    from plumbline.extract import FakeExtractor, FallbackExtractor

    class Overloaded(anthropic.APIError):
        def __init__(self, msg):  # skip the SDK's request/body arguments
            Exception.__init__(self, msg)

    class Down:
        model, provider = "claude-x", "anthropic"

        def __call__(self, image, media_type):
            raise Overloaded("overloaded")

    result, usage = FallbackExtractor(Down(), FakeExtractor({}))(b"img", "image/png")
    assert usage["model"] == "fake" and usage["fallback_from"] == ["claude-x"]
