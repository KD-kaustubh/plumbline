"""Plumbline as an MCP server, so Amber (or any MCP client) can call it directly.

Run: uv run plumbline-mcp   (stdio). Env: PLUMBLINE_PROJECT, PLUMBLINE_LEDGER, ANTHROPIC_API_KEY.
"""

import mimetypes
import os
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from plumbline import core
from plumbline.extract import make_extractor
from plumbline.ledger import Ledger
from plumbline.records import load_records, po_ref
from plumbline.schema import CheckResult, ItemVerdict

PROJECT = Path(os.environ.get("PLUMBLINE_PROJECT", "data/project_alpha"))
LEDGER = Path(os.environ.get("PLUMBLINE_LEDGER", "plumbline.db"))
MAX_BYTES = 10 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}

server = MCPServer(
    "plumbline",
    instructions="Site-to-system check for construction and data-centre jobs. Send photos of equipment nameplates, "
                 "packing slips or room signs; get back verdicts (MATCH, SHORT, OVER, WRONG_LOCATION, NOT_APPROVED, "
                 "SPEC_DEVIATION, CANNOT_MATCH), each citing the PO line, submittal, spec clause, drawing or photo region "
                 "it came from, with a confidence score. CANNOT_MATCH means a person must check. Actions are drafts only.",
)
_state: dict = {}


def _ledger() -> Ledger:
    if "ledger" not in _state:
        _state["ledger"] = Ledger(LEDGER)
    return _state["ledger"]


def _extractor():
    if "extractor" not in _state:
        _state["extractor"] = make_extractor()
    return _state["extractor"]


def _load(path: str) -> tuple[bytes, str]:
    p = Path(path)
    media_type = mimetypes.guess_type(p.name)[0]
    if not p.is_file():
        raise ValueError(f"not a file: {path}")
    if media_type not in IMAGE_TYPES:
        raise ValueError(f"not a supported image type ({media_type}): {path}")
    if p.stat().st_size > MAX_BYTES:
        raise ValueError(f"image over 10 MB: {path}")
    return p.read_bytes(), media_type


@server.tool()
def check_photos(image_paths: list[str], room_id: str | None = None) -> CheckResult:
    """Check site photos against the project's records.

    image_paths: local paths to JPEG/PNG/WebP photos (nameplate, packing slip, delivery tag, room sign).
    room_id: where the photo was taken, if known; a room-sign photo in the same call also sets it.
    Returns a CheckResult: per-item verdicts with evidence and confidence, plus draft actions
    (hold tag, shortage claim, back-order request, RFI) that all require human approval before use.
    """
    r = core.check_photos([_load(p) for p in image_paths], room_id, PROJECT, _ledger(), _extractor())
    _ledger().save_check(r)
    return r


@server.tool()
def ledger_status(po_id: str) -> list[dict]:
    """Ordered vs received quantity for every line of a purchase order, from all packing slips checked so far."""
    return [{k: v for k, v in line.items() if k != "description"} for line in po_lines(po_id)]


def po_lines(po_id: str | None = None) -> list[dict]:
    """Ordered vs received per PO line (all POs when po_id is None); shared by MCP and the web board."""
    rec, lg = load_records(PROJECT), _ledger()
    out = []
    for row in (r for r in rec.po_lines if po_id is None or r["po_id"] == po_id):
        ref = po_ref(row)
        got = lg.received(ref)
        status = "MATCH" if got == row["qty"] else ("SHORT" if got < row["qty"] else "OVER")
        out.append({"po_ref": ref, "model": row["model"], "description": row["description"],
                    "ordered": row["qty"], "received": got, "status": status})
    return out


@server.tool()
def list_open_flags() -> list[ItemVerdict]:
    """Every item whose latest check is not MATCH (wrong location, short, not approved, etc.)."""
    return _ledger().open_flags()


def main() -> None:
    server.run()
