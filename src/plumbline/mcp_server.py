"""Plumbline as an MCP server, so Amber (or any MCP client) can call it directly.

Local (default):  uv run --env-file .env plumbline-mcp              stdio; photos by local path or base64
Remote (opt-in):  uv run --env-file .env plumbline-mcp --http       Streamable HTTP at http://127.0.0.1:8765/mcp,
                  every request needs `Authorization: Bearer $PLUMBLINE_API_KEY`; photos by base64 only.
Env: PLUMBLINE_PROJECT, PLUMBLINE_LEDGER, PLUMBLINE_PROVIDER (+ its key), PLUMBLINE_API_KEY, PLUMBLINE_MCP_HOST/PORT.
"""

import argparse
import os
import sqlite3
import sys
import threading
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from plumbline import auth, core
from plumbline.extract import _provider_errors, make_extractor
from plumbline.images import MAX_BYTES, MAX_IMAGES, ImageError, check_bytes, decode_b64
from plumbline.ledger import Ledger
from plumbline.records import load_records, po_ref
from plumbline.schema import CheckResult, ItemVerdict, StoredCheck

PROJECT = Path(os.environ.get("PLUMBLINE_PROJECT", "data/project_alpha"))
LEDGER = Path(os.environ.get("PLUMBLINE_LEDGER", "plumbline.db"))
LOCK = threading.Lock()  # one shared SQLite connection: one check at a time (web and MCP both use it)

server = MCPServer(
    "plumbline",
    instructions="Site-to-system check for construction and data-centre jobs. Send photos of equipment nameplates, "
                 "packing slips or room signs (check_images takes base64; check_photos takes local paths and works "
                 "over stdio only). Get back verdicts (MATCH, SHORT, OVER, WRONG_LOCATION, NOT_APPROVED, "
                 "SPEC_DEVIATION, CANNOT_MATCH), each citing the PO line, submittal, spec clause, drawing schedule row "
                 "or photo region it came from, with a confidence score. CANNOT_MATCH means a person must check. "
                 "Actions are drafts only. get_check and recent_checks read stored results.",
)
_state: dict = {}  # "ledger", "extractor", "remote" (True when serving over HTTP)


class ImageIn(BaseModel):
    data: str = Field(description="The photo, base64-encoded (no data: prefix).")
    media_type: str | None = Field(default=None, description="image/jpeg, image/png, image/webp or image/gif. "
                                                              "Optional: the type is read from the bytes.")


def _ledger() -> Ledger:
    if "ledger" not in _state:
        _state["ledger"] = Ledger(LEDGER)
    return _state["ledger"]


def _extractor():
    if "extractor" not in _state:
        try:
            _state["extractor"] = make_extractor()
        except KeyError as e:  # the provider's key is not in the environment
            raise ToolError(f"The model provider is not configured: set {e.args[0]}.") from None
    return _state["extractor"]


def _load(path: str) -> tuple[bytes, str]:
    p = Path(path)
    if not p.is_file():
        raise ToolError(f"Not a file: {path}")
    if p.stat().st_size > MAX_BYTES:
        raise ToolError(f"Image over 10 MB: {path}")
    try:
        return check_bytes(p.read_bytes())
    except ImageError as e:
        raise ToolError(f"{e} ({path})") from None


def _run(images: list[tuple[bytes, str]], room_id: str | None) -> CheckResult:
    if not 1 <= len(images) <= MAX_IMAGES:
        raise ToolError(f"Send between 1 and {MAX_IMAGES} photos.")
    extractor = _extractor()
    try:
        with LOCK:
            r = core.check_photos(images, room_id, PROJECT, _ledger(), extractor)
            _ledger().save_check(r)
    except _provider_errors():
        raise ToolError("The model service could not be reached or rejected the request. Try again later.") from None
    except sqlite3.Error:
        raise ToolError("The site ledger could not be read or written.") from None
    return r


@server.tool()
def check_photos(image_paths: list[str], room_id: str | None = None) -> CheckResult:
    """Check site photos, given as local file paths, against the project's records.

    Local (stdio) use only; a remote caller must use check_images.
    image_paths: local paths to JPEG/PNG/WebP/GIF photos (nameplate, packing slip, delivery tag, room sign).
    room_id: where the photo was taken, if known; a room-sign photo in the same call also sets it.
    Returns a CheckResult: per-item verdicts with evidence and confidence, plus draft actions
    (hold tag, shortage claim, back-order request, RFI) that all require human approval before use.
    """
    if _state.get("remote"):
        raise ToolError("File paths are not accepted over the remote endpoint. Send the photos with check_images.")
    if not 1 <= len(image_paths) <= MAX_IMAGES:
        raise ToolError(f"Send between 1 and {MAX_IMAGES} photos.")
    return _run([_load(p) for p in image_paths], room_id)


@server.tool()
def check_images(images: list[ImageIn], room_id: str | None = None) -> CheckResult:
    """Check site photos sent as base64 against the project's records. Works locally and over the remote endpoint.

    images: 1 to 6 photos (nameplate, packing slip, delivery tag, room sign), each under 10 MB.
    room_id: where the photos were taken, if known; a room-sign photo in the same call also sets it.
    Returns the same CheckResult as check_photos.
    """
    if not 1 <= len(images) <= MAX_IMAGES:
        raise ToolError(f"Send between 1 and {MAX_IMAGES} photos.")
    try:
        decoded = [decode_b64(i.data, i.media_type) for i in images]
    except ImageError as e:
        raise ToolError(str(e)) from None
    return _run(decoded, room_id)


@server.tool()
def get_check(check_id: str) -> StoredCheck:
    """One stored check by its check_id (as returned by check_images / check_photos / recent_checks)."""
    if not check_id or len(check_id) > 64:
        raise ToolError("check_id must be a non-empty id of at most 64 characters.")
    try:
        with LOCK:
            row = _ledger().get_check(check_id)
    except sqlite3.Error:
        raise ToolError("The site ledger could not be read.") from None
    if row is None:
        raise ToolError(f"No check with id {check_id!r}.")
    return StoredCheck.model_validate(row)


@server.tool()
def recent_checks(limit: int = 20) -> list[StoredCheck]:
    """Stored checks, newest first, each with when it ran and its worst verdict. limit: 1 to 200."""
    if not 1 <= limit <= 200:
        raise ToolError("limit must be between 1 and 200.")
    try:
        with LOCK:
            rows = _ledger().recent_checks(limit)
    except sqlite3.Error:
        raise ToolError("The site ledger could not be read.") from None
    return [StoredCheck.model_validate(r) for r in rows]


@server.tool()
def ledger_status(po_id: str) -> list[dict]:
    """Ordered vs received quantity for every line of a purchase order, from all packing slips checked so far.
    An unknown po_id returns an empty list."""
    with LOCK:  # po_lines itself is unlocked because the web API calls it while holding LOCK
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
    try:
        with LOCK:
            return _ledger().open_flags()
    except sqlite3.Error:
        raise ToolError("The site ledger could not be read.") from None


def http_app(key: str, host: str = "127.0.0.1"):
    """The Streamable HTTP MCP app at /mcp, behind the shared key. Paths are refused in this mode."""
    _state["remote"] = True
    # room for 6 base64 photos of up to 10 MB each plus the JSON envelope
    body = MAX_IMAGES * ((MAX_BYTES * 4) // 3 + 1024) + 64 * 1024
    return auth.RequireKey(server.streamable_http_app(host=host, max_request_body_size=body), key)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="plumbline-mcp", description="Plumbline MCP server (stdio by default).")
    ap.add_argument("--http", action="store_true", help="serve Streamable HTTP at /mcp instead of stdio (needs PLUMBLINE_API_KEY)")
    ap.add_argument("--host", default=os.environ.get("PLUMBLINE_MCP_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("PLUMBLINE_MCP_PORT", "8765")))
    a = ap.parse_args(argv)
    if not a.http:
        server.run()
        return
    key = auth.configured_key()
    if key is None:
        sys.exit(f"plumbline-mcp --http refuses to start without {auth.ENV}: set it to a long random string.")
    import uvicorn

    print(f"Plumbline MCP (Streamable HTTP) on http://{a.host}:{a.port}/mcp; key required.", file=sys.stderr)
    uvicorn.run(http_app(key, a.host), host=a.host, port=a.port, log_level="warning")
