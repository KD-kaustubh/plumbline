from pathlib import Path

from plumbline.records import latest_submittal, load_records, po_ref

ALPHA = Path(__file__).parents[1] / "data" / "project_alpha"
BETA = Path(__file__).parents[1] / "data" / "project_beta"


def test_load_alpha_counts():
    rec = load_records(ALPHA)
    assert len(rec.po_lines) >= 18
    for row in rec.po_lines:
        assert row["qty"] == len(row["tags"])
        for tag in row["tags"]:
            assert tag in rec.schedule, tag
    for s in rec.schedule.values():
        assert s["room_id"] in rec.rooms, s["room_id"]


def test_beta_is_consistent():
    rec = load_records(BETA)
    for row in rec.po_lines:
        for tag in row["tags"]:
            assert tag in rec.schedule, tag


def test_latest_submittal_picks_highest_rev():
    rec = load_records(ALPHA)
    assert latest_submittal(rec, "CRAH-2")["status"] == "APPROVED"
    assert latest_submittal(rec, "FUEL-1") is None


def test_po_ref_format():
    assert po_ref({"po_id": "PO-4471", "line": "3"}) == "PO-4471#L3"
