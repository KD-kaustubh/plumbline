from conftest import ALPHA, plate, room_tag, slip

from plumbline.core import check_photos
from plumbline.extract import FakeExtractor, sha256
from plumbline.ledger import Ledger
from plumbline.schema import Extraction


def img(name: str) -> tuple[bytes, str]:
    return (name.encode(), "image/jpeg")


def test_room_tag_plus_plate_wrong_location(tmp_path):
    fx = FakeExtractor({sha256(b"room"): room_tag("L3-PR-02"), sha256(b"plate"): plate("ATC-0910-W", "CH-2")})
    r = check_photos([img("room"), img("plate")], None, ALPHA, Ledger(tmp_path / "l.db"), fx)
    assert r.room_id == "L3-PR-02"
    assert [v.status for v in r.verdicts] == ["WRONG_LOCATION"]
    assert [a.kind for a in r.actions] == ["HOLD_TAG"]
    assert all(a.requires_approval for a in r.actions)


def test_unknown_room_tag_is_ignored(tmp_path):
    fx = FakeExtractor({sha256(b"room"): room_tag("ZZ-99"), sha256(b"plate"): plate("ATC-0910-W", "CH-2")})
    r = check_photos([img("room"), img("plate")], None, ALPHA, Ledger(tmp_path / "l.db"), fx)
    assert r.room_id is None


def test_split_delivery_across_two_checks(tmp_path):
    lg = Ledger(tmp_path / "l.db")
    fx = FakeExtractor({sha256(b"s1"): slip("PO-4473", [("VP-PDU300", 4, "2", None)]),
                        sha256(b"s2"): slip("PO-4473", [("VP-PDU300", 2, "2", None)])})
    r1 = check_photos([img("s1")], "L2-DH-02", ALPHA, lg, fx)
    assert r1.verdicts[0].status == "SHORT"
    assert {a.kind for a in r1.actions} == {"SHORTAGE_CLAIM", "BACKORDER_REQUEST"}
    r2 = check_photos([img("s2")], "L2-DH-02", ALPHA, lg, fx)
    assert r2.verdicts[0].status == "MATCH" and r2.actions == []


def test_same_slip_resubmitted_does_not_double_count(tmp_path):
    lg = Ledger(tmp_path / "l.db")
    fx = FakeExtractor({sha256(b"s1"): slip("PO-4473", [("VP-PDU300", 6, "2", None)])})
    check_photos([img("s1")], None, ALPHA, lg, fx)
    r = check_photos([img("s1")], None, ALPHA, lg, fx)
    assert r.verdicts[0].status == "MATCH"


def test_unreadable_photo_cannot_match(tmp_path):
    fx = FakeExtractor({sha256(b"blur"): Extraction.empty()})
    r = check_photos([img("blur")], "L4-PR-01", ALPHA, Ledger(tmp_path / "l.db"), fx)
    assert [v.status for v in r.verdicts] == ["CANNOT_MATCH"]
    assert r.verdicts[0].needs_human and r.actions == []


def test_repeat_photo_uses_cache(tmp_path):
    lg = Ledger(tmp_path / "l.db")
    fx = FakeExtractor({sha256(b"plate"): plate("ATC-0910-W", "CH-2")})
    check_photos([img("plate")], "L4-PR-01", ALPHA, lg, fx)
    check_photos([img("plate")], "L4-PR-01", ALPHA, lg, fx)
    assert fx.calls == 1


def test_not_approved_drafts_rfi(tmp_path):
    fx = FakeExtractor({sha256(b"vfd"): plate("ND-480-150", "VFD-1", mfr="Norrland Drives")})
    r = check_photos([img("vfd")], "L4-PR-01", ALPHA, Ledger(tmp_path / "l.db"), fx)
    assert [a.kind for a in r.actions] == ["RFI"]
    assert any("S-262923-01" in ref for ref in r.actions[0].refs)


class RefuseOnce:
    model = "fake"

    def __init__(self, ex):
        self.ex, self.calls = ex, 0

    def __call__(self, image, media_type):
        self.calls += 1
        if self.calls == 1:
            return Extraction.empty(), {"input_tokens": 0, "output_tokens": 0, "model": "fake", "refused": True}
        return self.ex, {"input_tokens": 0, "output_tokens": 0, "model": "fake"}


def test_refused_photo_is_retried_not_cached(tmp_path):
    lg, fx = Ledger(tmp_path / "l.db"), RefuseOnce(plate("ATC-0910-W", "CH-2"))
    assert check_photos([img("p")], "L4-PR-01", ALPHA, lg, fx).verdicts[0].status == "CANNOT_MATCH"
    assert check_photos([img("p")], "L4-PR-01", ALPHA, lg, fx).verdicts[0].status == "MATCH"


def test_room_sign_with_only_the_name_resolves_room(tmp_path):
    fx = FakeExtractor({sha256(b"room"): room_tag("LEVEL 3 PLANT ROOM"), sha256(b"plate"): plate("ATC-0910-W", "CH-2")})
    r = check_photos([img("room"), img("plate")], None, ALPHA, Ledger(tmp_path / "l.db"), fx)
    assert r.room_id == "L3-PR-02" and r.verdicts[0].status == "WRONG_LOCATION"


def test_unresolved_room_sign_never_reports_match(tmp_path):
    fx = FakeExtractor({sha256(b"room"): room_tag("ZZ-99"), sha256(b"plate"): plate("ATC-0910-W", "CH-2")})
    r = check_photos([img("room"), img("plate")], None, ALPHA, Ledger(tmp_path / "l.db"), fx)
    v = r.verdicts[0]
    assert v.status == "CANNOT_MATCH" and v.needs_human and "location not checked" in v.findings[0].message
