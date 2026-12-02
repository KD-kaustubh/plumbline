"""Evidence and run metadata: every finding traceable, model calls recorded honestly, old stored checks still load."""

import json
import urllib.error

from conftest import ALPHA, plate, png

from plumbline.core import check_photos
from plumbline.extract import AIPipeExtractor, FakeExtractor, FallbackExtractor, GroqExtractor, known_cost, sha256
from plumbline.ledger import Ledger
from plumbline.match import judge_nameplate
from plumbline.schema import CheckResult, Evidence


def _reply(ex, usage=None):
    return {"choices": [{"message": {"content": ex.model_dump_json()}}], **({"usage": usage} if usage else {})}


def test_not_approved_findings_cite_the_photo(alpha):
    for p, room in ((plate("ND-480-150", "VFD-1", mfr="Norrland Drives"), "L4-PR-01"), (plate("HP-FT10K", "FUEL-1"), "GY-01")):
        v = judge_nameplate(p, alpha, room, "IMG_abcd1234")
        f = next(x for x in v.findings if x.code == "NOT_APPROVED")
        photo = [e for e in f.evidence if e.source == "photo"]
        assert photo and photo[0].ref.startswith("IMG_abcd1234 bbox") and photo[0].role == "observed"
        assert any(e.role == "expected" for e in f.evidence)


def test_every_nameplate_finding_cites_the_photo(alpha):
    low = [("capacity", "850", "TR")]
    cases = [(plate("ATC-0910-W", "CH-2"), "L4-PR-01"), (plate("ATC-0910-W", "CH-2"), "L3-PR-02"),
             (plate("ATC-0640-W", "CH-2"), "L4-PR-01"), (plate("ATC-0910-W", "CH-1", ratings=low), "L4-PR-01"),
             (plate("HP-FT10K", "FUEL-1"), "GY-01"), (plate("ZZ-404"), "L4-PR-01")]
    seen = set()
    for p, room in cases:
        v = judge_nameplate(p, alpha, room, "IMG_1")
        for f in v.findings:
            seen.add(f.code)
            assert any(e.source == "photo" for e in f.evidence), f.code
    assert {"MATCH", "WRONG_LOCATION", "NOT_APPROVED", "SPEC_DEVIATION", "CANNOT_MATCH"} <= seen


def test_confidence_is_split_into_reading_and_matching(alpha):
    v = judge_nameplate(plate("ATC-0910-W", "CH-2", conf=0.9), alpha, "L4-PR-01", "IMG_1")
    assert v.extraction_confidence == 0.9 and v.match_score == 1.0
    assert v.confidence == round(v.extraction_confidence * v.match_score, 3)


def test_evidence_roles():
    assert Evidence(source="photo", ref="IMG_1", detail="d").role == "observed"
    assert Evidence(source="ledger", ref="PO#L1", detail="d").role == "derived"
    assert {Evidence(source=s, ref="r", detail="d").role for s in ("po", "submittal", "spec", "drawing")} == {"expected"}


def test_model_calls_recorded_and_cache_marked(tmp_path):
    data = png(b"p")
    fx = FakeExtractor({sha256(data): plate("ATC-0910-W", "CH-2")})
    lg = Ledger(tmp_path / "l.db")
    first = check_photos([(data, "image/png")], "L4-PR-01", ALPHA, lg, fx)
    c = first.calls[0]
    assert c.photo == f"IMG_{sha256(data)[:8]}" and not c.cached and c.provider == "fake" and c.duration_ms is not None
    second = check_photos([(data, "image/png")], "L4-PR-01", ALPHA, lg, fx)
    assert second.calls[0].cached and second.calls[0].cost_usd == 0.0 and fx.calls == 1


def test_fallback_is_recorded_in_the_result(tmp_path):
    def down(url, headers, body):
        raise urllib.error.HTTPError(url, 402, "Payment Required", {}, None)

    data = png(b"q")
    fb = FallbackExtractor(AIPipeExtractor(token="a", post=down),
                           GroqExtractor(token="g", post=lambda u, h, b: _reply(plate("ATC-0910-W", "CH-2"),
                                                                                {"prompt_tokens": 900, "completion_tokens": 300})))
    r = check_photos([(data, "image/png")], "L4-PR-01", ALPHA, Ledger(tmp_path / "l.db"), fb)
    c = r.calls[0]
    assert c.provider == "groq" and c.fallback_from == ["gpt-4.1-mini"] and c.model == GroqExtractor.DEFAULT_MODEL
    assert (c.input_tokens, c.output_tokens) == (900, 300)
    assert c.cost_usd is None  # Groq is not priced here: unknown, not $0
    assert r.verdicts[0].status == "MATCH"


def test_missing_usage_is_unknown_not_zero():
    ex, usage = AIPipeExtractor(token="a", post=lambda u, h, b: _reply(plate("X1")))(b"img", "image/jpeg")
    assert usage["input_tokens"] is None and known_cost(usage) is None
    _, priced = AIPipeExtractor(token="a", post=lambda u, h, b: _reply(plate("X1"), {"prompt_tokens": 1000, "completion_tokens": 100}))(b"i", "image/jpeg")
    assert abs(known_cost(priced) - (1000 * 0.40 + 100 * 1.60) / 1e6) < 1e-12


def test_checks_stored_before_the_new_fields_still_load(tmp_path):
    old = {"check_id": "old1", "room_id": None, "actions": [], "model": "gpt-4.1-mini", "cost_usd": 0.001, "latency_ms": 5,
           "verdicts": [{"tag": "CH-2", "po_ref": "PO-4471#L1", "status": "MATCH", "confidence": 0.9, "needs_human": False,
                         "findings": [{"code": "MATCH", "message": "m", "evidence": [{"source": "po", "ref": "PO-4471#L1", "detail": "d"}]}]}]}
    lg = Ledger(tmp_path / "l.db")
    lg.db.execute("INSERT INTO checks (check_id, at, result_json) VALUES (?,?,?)", ("old1", "2026-11-27T00:00:00+00:00", json.dumps(old)))
    got = lg.get_check("old1")
    assert got["calls"] == [] and got["verdicts"][0]["extraction_confidence"] is None and got["worst"] == "MATCH"
    assert CheckResult.model_validate(got).verdicts[0].findings[0].evidence[0].role == "expected"
