from conftest import plate

from plumbline.ledger import Ledger


def test_partial_deliveries_sum(tmp_path):
    lg = Ledger(tmp_path / "l.db")
    lg.record("a" * 64, None, plate("X"), {"PO-1#L1": 4})
    lg.record("b" * 64, None, plate("X"), {"PO-1#L1": 2})
    assert lg.received("PO-1#L1") == 6


def test_same_photo_twice_counts_once(tmp_path):
    lg = Ledger(tmp_path / "l.db")
    for _ in range(2):
        lg.record("a" * 64, None, plate("X"), {"PO-1#L1": 4})
    assert lg.totals() == {"PO-1#L1": 4}
    assert lg.seen("a" * 64) and not lg.seen("c" * 64)


def test_survives_reopen_and_caches_extraction(tmp_path):
    p = tmp_path / "l.db"
    Ledger(p).record("a" * 64, "L4-PR-01", plate("ATC-0910-W"), {"PO-1#L1": 1})
    lg = Ledger(p)
    assert lg.totals() == {"PO-1#L1": 1}
    assert lg.cached_extraction("a" * 64).model.value == "ATC-0910-W"
    assert lg.cached_extraction("z" * 64) is None


def test_checks_persist_and_flags_take_latest(tmp_path):
    from plumbline.schema import CheckResult, Evidence, Finding, ItemVerdict

    def res(cid, status):
        f = Finding(code=status, message="m", evidence=[Evidence(source="po", ref="PO-1#L1", detail="d")])
        v = ItemVerdict(tag="CH-2", po_ref="PO-1#L1", status=status, findings=[f], confidence=0.9, needs_human=False)
        return CheckResult(check_id=cid, room_id=None, verdicts=[v], actions=[], model="fake", cost_usd=0, latency_ms=1)

    p = tmp_path / "l.db"
    Ledger(p).save_check(res("a", "WRONG_LOCATION"))
    assert [v.status for v in Ledger(p).open_flags()] == ["WRONG_LOCATION"]
    Ledger(p).save_check(res("b", "MATCH"))
    assert Ledger(p).open_flags() == []


def test_recent_checks_newest_first_with_limit_and_worst(tmp_path):
    from plumbline.schema import CheckResult, Evidence, Finding, ItemVerdict

    def res(cid, statuses):
        vs = [ItemVerdict(tag=f"T{i}", po_ref=None, status=s,
                          findings=[Finding(code=s, message="m", evidence=[Evidence(source="po", ref="r", detail="d")])],
                          confidence=0.9, needs_human=False) for i, s in enumerate(statuses)]
        return CheckResult(check_id=cid, room_id="R1", verdicts=vs, actions=[], model="fake", cost_usd=0, latency_ms=1)

    lg = Ledger(tmp_path / "l.db")
    assert lg.recent_checks() == []
    lg.save_check(res("a", ["MATCH"]))
    lg.save_check(res("b", ["MATCH", "WRONG_LOCATION"]))
    lg.save_check(res("c", []))
    rows = lg.recent_checks(limit=2)
    assert [r["check_id"] for r in rows] == ["c", "b"]
    assert rows[0]["worst"] is None and rows[1]["worst"] == "WRONG_LOCATION"
    assert rows[1]["at"] and rows[1]["room_id"] == "R1" and len(rows[1]["verdicts"]) == 2
