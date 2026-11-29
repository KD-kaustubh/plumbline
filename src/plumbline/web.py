"""HTTP API + phone page. Same core as the MCP server; run `uv run --env-file .env plumbline-web` and open it on a phone on the same Wi-Fi."""

import base64
import binascii
import threading
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from plumbline import core, mcp_server
from plumbline.records import load_records

MAX_IMAGES = 6
_lock = threading.Lock()  # one shared SQLite connection: one check at a time
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def _bad(msg: str) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=400)


async def project(_: Request) -> JSONResponse:
    rec = load_records(mcp_server.PROJECT)
    return JSONResponse({"name": Path(mcp_server.PROJECT).name,
                         "rooms": [{"room_id": r["room_id"], "name": r["name"], "level": r["level"]} for r in rec.rooms.values()]})


async def check(request: Request) -> JSONResponse:
    try:
        body = await request.json()
        items = body["images"]
        room_id = body.get("room_id") or None
    except (ValueError, KeyError, TypeError, AttributeError):
        return _bad("Send JSON with an images list.")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_IMAGES:
        return _bad(f"Send between 1 and {MAX_IMAGES} photos.")
    images = []
    for it in items:
        mt = it.get("media_type") if isinstance(it, dict) else None
        if mt not in mcp_server.IMAGE_TYPES:
            return _bad("Photos must be JPEG, PNG, WebP or GIF.")
        try:
            data = base64.b64decode(it.get("data", ""), validate=True)
        except (binascii.Error, ValueError):
            return _bad("A photo could not be decoded.")
        if not data or len(data) > mcp_server.MAX_BYTES:
            return _bad("Each photo must be under 10 MB.")
        images.append((data, mt))

    def run():
        with _lock:
            r = core.check_photos(images, room_id, mcp_server.PROJECT, mcp_server._ledger(), mcp_server._extractor())
            mcp_server._ledger().save_check(r)
            return r

    try:
        r = await run_in_threadpool(run)
    except OSError:  # network failure reaching the model
        return JSONResponse({"error": "Could not reach the model service. Try again in a moment."}, status_code=502)
    return JSONResponse(r.model_dump())


async def flags(_: Request) -> JSONResponse:
    def run():
        with _lock:
            return [v.model_dump() for v in mcp_server._ledger().open_flags()]

    return JSONResponse(await run_in_threadpool(run))


async def ledger(_: Request) -> JSONResponse:
    def run():
        with _lock:
            return mcp_server.po_lines()

    return JSONResponse(await run_in_threadpool(run))


async def checks(request: Request) -> JSONResponse:
    try:
        limit = min(200, max(1, int(request.query_params.get("limit", "50"))))
    except ValueError:
        return _bad("limit must be a whole number.")

    def run():
        with _lock:
            return mcp_server._ledger().recent_checks(limit)

    return JSONResponse(await run_in_threadpool(run))


async def api_missing(_: Request) -> JSONResponse:
    return JSONResponse({"error": "No such API route."}, status_code=404)


def build_app() -> Starlette:
    routes = [Route("/api/project", project), Route("/api/check", check, methods=["POST"]),
              Route("/api/flags", flags), Route("/api/ledger", ledger), Route("/api/checks", checks), Route("/api/{rest:path}", api_missing)]
    if DIST.is_dir():
        static = StaticFiles(directory=DIST, html=True)

        async def page(request: Request):
            # app routes like /app/board are client-side: serve index.html for any path that is not a file
            try:
                return await static.get_response(request.path_params["path"] or "index.html", request.scope)
            except HTTPException:
                return FileResponse(DIST / "index.html")

        routes.append(Route("/{path:path}", page))
    return Starlette(routes=routes)


app = build_app()


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
