from conftest import plate, slip

from plumbline.match import judge_nameplate, judge_slip, slip_receipts

CH_OK = [("capacity", "900", "TR"), ("voltage", "4160", "V"), ("refrigerant", "R-1233zd", None)]


def codes(v):
    return [x.code for x in v.findings]


def test_right_item_right_room_matches(alpha):
    v = judge_nameplate(plate("ATC-0910-W", "CH-2", ratings=CH_OK), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "MATCH"
    assert v.po_ref == "PO-4471#L1"
    assert all(x.evidence for x in v.findings)
    assert v.confidence >= 0.75 and not v.needs_human


def test_wrong_room_flags_location_with_drawing_ref(alpha):
    v = judge_nameplate(plate("ATC-0910-W", "CH-2"), alpha, "L3-PR-02", "IMG_1")
    assert v.status == "WRONG_LOCATION"
    refs = [e.ref for x in v.findings for e in x.evidence]
    assert any("M-401" in r and "CH-2" in r for r in refs)


def test_wrong_room_without_tag_uses_line_rooms(alpha):
    v = judge_nameplate(plate("ATC-0910-W"), alpha, "L3-PR-02", "IMG_1")
    assert "WRONG_LOCATION" in codes(v)


def test_revise_resubmit_is_not_approved(alpha):
    v = judge_nameplate(plate("ND-480-150", "VFD-1", mfr="Norrland Drives"), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "NOT_APPROVED"
    assert any(e.source == "submittal" and "S-262923-01" in e.ref for x in v.findings for e in x.evidence)


def test_missing_submittal_is_not_approved(alpha):
    v = judge_nameplate(plate("HP-FT10K", "FUEL-1"), alpha, "GY-01", "IMG_1")
    assert v.status == "NOT_APPROVED"


def test_superseded_rev_uses_latest(alpha):
    v = judge_nameplate(plate("HA-CW150", "CRAH-2"), alpha, "L2-DH-01", "IMG_1")
    assert "NOT_APPROVED" not in codes(v)


def test_tagged_unit_with_wrong_model_is_not_approved(alpha):
    v = judge_nameplate(plate("ATC-0640-W", "CH-2"), alpha, "L4-PR-01", "IMG_1")
    assert "NOT_APPROVED" in codes(v)


def test_rating_below_schedule_deviates(alpha):
    low = [("capacity", "850", "TR"), ("voltage", "4160", "V")]
    v = judge_nameplate(plate("ATC-0910-W", "CH-1", ratings=low), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "SPEC_DEVIATION"
    srcs = {e.source for x in v.findings for e in x.evidence}
    assert {"spec", "drawing"} <= srcs


def test_wrong_refrigerant_deviates(alpha):
    r = [("refrigerant", "R-134a", None)]
    v = judge_nameplate(plate("ATC-0910-W", "CH-1", ratings=r), alpha, "L4-PR-01", "IMG_1")
    assert "SPEC_DEVIATION" in codes(v)


def test_rating_in_other_unit_is_not_flagged(alpha):
    r = [("capacity", "3165", "kW")]  # never convert or assume
    v = judge_nameplate(plate("ATC-0910-W", "CH-1", ratings=r), alpha, "L4-PR-01", "IMG_1")
    assert "SPEC_DEVIATION" not in codes(v)


def test_low_confidence_cannot_match(alpha):
    v = judge_nameplate(plate("ATC-0910-W", "CH-2", conf=0.5), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "CANNOT_MATCH" and v.needs_human


def test_unknown_model_cannot_match(alpha):
    v = judge_nameplate(plate("ZX-9999"), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "CANNOT_MATCH" and "not_on_po" in v.findings[0].message


def test_duplicate_model_resolved_by_room(alpha):
    v = judge_nameplate(plate("HA-CW150"), alpha, "L2-DH-02", "IMG_1")
    assert v.po_ref == "PO-4471#L4"
    assert v.status == "MATCH"


def test_duplicate_model_no_room_is_ambiguous(alpha):
    v = judge_nameplate(plate("HA-CW150"), alpha, None, "IMG_1")
    assert v.status == "CANNOT_MATCH" and "ambiguous" in v.findings[0].message


def test_slip_receipts_link_by_po_line(alpha):
    ex = slip("PO-4473", [("VP-PDU300", 4, "2", None)])
    assert slip_receipts(ex, alpha) == {"PO-4473#L2": 4}


def test_slip_short_then_line_not_on_po(alpha):
    ex = slip("PO-4473", [("VP-PDU300", 4, "2", None), ("QQ-123", 1, None, None)])
    vs = judge_slip(ex, alpha, {"PO-4473#L2": 4}, "IMG_2")
    short = next(v for v in vs if v.po_ref == "PO-4473#L2")
    assert short.status == "SHORT" and "2" in short.findings[0].message
    unknown = next(v for v in vs if v.po_ref is None)
    assert unknown.status == "CANNOT_MATCH" and "not_on_po" in unknown.findings[0].message


def test_slip_complete_and_over(alpha):
    ex = slip("PO-4472", [("KE-ATS800", 2, "6", None), ("KE-SB4000", 2, "1", None)])
    vs = {v.po_ref: v for v in judge_slip(ex, alpha, {"PO-4472#L6": 2, "PO-4472#L1": 2}, "IMG_3")}
    assert vs["PO-4472#L6"].status == "MATCH"
    assert vs["PO-4472#L1"].status == "OVER"


def test_different_refrigerant_same_number_deviates(alpha):
    r = [("refrigerant", "R-1233yd", None)]
    v = judge_nameplate(plate("ATC-0910-W", "CH-1", ratings=r), alpha, "L4-PR-01", "IMG_1")
    assert "SPEC_DEVIATION" in codes(v)


def test_po_tag_missing_from_drawing_cannot_match(alpha):
    alpha.schedule.pop("CH-2")
    v = judge_nameplate(plate("ATC-0910-W", "CH-2"), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "CANNOT_MATCH" and "not_on_drawing" in v.findings[0].message


def test_blank_scheduled_capacity_is_skipped(alpha):
    alpha.schedule["CH-1"]["capacity"] = ""
    low = [("capacity", "850", "TR")]
    v = judge_nameplate(plate("ATC-0910-W", "CH-1", ratings=low), alpha, "L4-PR-01", "IMG_1")
    assert v.status == "MATCH"


def test_dual_voltage_plate_meets_single_voltage_spec(alpha):
    r = [("voltage", "230/4160", "V")]
    v = judge_nameplate(plate("ATC-0910-W", "CH-1", ratings=r), alpha, "L4-PR-01", "IMG_1")
    assert "SPEC_DEVIATION" not in codes(v)
