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
