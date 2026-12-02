"""Site ledger: every photo is evidence; receipts are idempotent by photo hash and add up across deliveries."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from plumbline.schema import CheckResult, Extraction, ItemVerdict, worst

_SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (sha256 TEXT PRIMARY KEY, at TEXT, room_id TEXT, extraction_json TEXT);
CREATE TABLE IF NOT EXISTS receipts (sha256 TEXT, po_ref TEXT, qty INTEGER, PRIMARY KEY (sha256, po_ref));
CREATE TABLE IF NOT EXISTS checks (seq INTEGER PRIMARY KEY AUTOINCREMENT, check_id TEXT UNIQUE, at TEXT, result_json TEXT);
"""


class Ledger:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(Path(path), check_same_thread=False)
        self.db.executescript(_SCHEMA)

    def seen(self, sha256: str) -> bool:
        return self.db.execute("SELECT 1 FROM observations WHERE sha256=?", (sha256,)).fetchone() is not None

    def record(self, sha256: str, room_id: str | None, ex: Extraction, receipts: dict[str, int]) -> None:
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO observations VALUES (?,?,?,?)",
                            (sha256, datetime.now(timezone.utc).isoformat(), room_id, ex.model_dump_json()))
            self.db.executemany("INSERT OR IGNORE INTO receipts VALUES (?,?,?)",
                                [(sha256, ref, qty) for ref, qty in receipts.items()])

    def received(self, po_ref: str) -> int:
        return self.db.execute("SELECT COALESCE(SUM(qty),0) FROM receipts WHERE po_ref=?", (po_ref,)).fetchone()[0]

    def totals(self) -> dict[str, int]:
        return dict(self.db.execute("SELECT po_ref, SUM(qty) FROM receipts GROUP BY po_ref").fetchall())

    def cached_extraction(self, sha256: str) -> Extraction | None:
        row = self.db.execute("SELECT extraction_json FROM observations WHERE sha256=?", (sha256,)).fetchone()
        return Extraction.model_validate_json(row[0]) if row else None

    def save_check(self, r: CheckResult) -> None:
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO checks (check_id, at, result_json) VALUES (?,?,?)",
                            (r.check_id, datetime.now(timezone.utc).isoformat(), r.model_dump_json()))

    def open_flags(self) -> list[ItemVerdict]:
        """Latest verdict per item across all checks, keeping only those that are not MATCH."""
        latest: dict[str, ItemVerdict] = {}
        for (js,) in self.db.execute("SELECT result_json FROM checks ORDER BY seq"):
            r = CheckResult.model_validate_json(js)
            for i, v in enumerate(r.verdicts):
                latest[v.tag or v.po_ref or f"{r.check_id}/{i}"] = v
        return [v for v in latest.values() if v.status != "MATCH"]

    def recent_checks(self, limit: int = 50) -> list[dict]:
        """Stored checks, newest first, each with its time and worst verdict (None when it judged no item)."""
        rows = self.db.execute("SELECT at, result_json FROM checks ORDER BY seq DESC LIMIT ?", (limit,)).fetchall()
        return [_stored(at, js) for at, js in rows]

    def get_check(self, check_id: str) -> dict | None:
        """One stored check by id, in the same shape as recent_checks; None when there is no such check."""
        row = self.db.execute("SELECT at, result_json FROM checks WHERE check_id=?", (check_id,)).fetchone()
        return _stored(*row) if row else None


def _stored(at: str, js: str) -> dict:
    r = CheckResult.model_validate_json(js).model_dump()
    codes = [v["status"] for v in r["verdicts"]]
    return {**r, "at": at, "worst": worst(codes) if codes else None}
