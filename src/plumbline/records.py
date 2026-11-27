"""Load a project's records (POs, submittals, drawing schedule, spec, rooms) from CSV."""

import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Records:
    po_lines: list[dict]
    submittals: list[dict]
    schedule: dict[str, dict]  # by tag
    spec_reqs: list[dict]
    rooms: dict[str, dict]  # by room_id


def _read(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _tags(s: str) -> list[str]:
    return [t.strip() for t in s.split(";") if t.strip()]


def load_records(project_dir: Path) -> Records:
    project_dir = Path(project_dir)
    pos = _read(project_dir / "pos.csv")
    for r in pos:
        r["tags"] = _tags(r["tags"])
        r["qty"] = int(r["qty"])
    subs = _read(project_dir / "submittals.csv")
    for r in subs:
        r["tags"] = _tags(r["tags"])
        r["rev"] = int(r["rev"])
    return Records(
        po_lines=pos,
        submittals=subs,
        schedule={r["tag"]: r for r in _read(project_dir / "schedule.csv")},
        spec_reqs=_read(project_dir / "spec_reqs.csv"),
        rooms={r["room_id"]: r for r in _read(project_dir / "rooms.csv")},
    )


def latest_submittal(rec: Records, tag: str) -> dict | None:
    rows = [s for s in rec.submittals if tag in s["tags"]]
    return max(rows, key=lambda s: s["rev"]) if rows else None


def po_ref(row: dict) -> str:
    return f"{row['po_id']}#L{row['line']}"
