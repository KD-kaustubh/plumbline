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
