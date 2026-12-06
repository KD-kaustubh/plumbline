"""HTTP API + phone page. Same core as the MCP server.

Laptop only:      uv run --env-file .env plumbline-web                       (http://127.0.0.1:8000)
Phone on Wi-Fi:   PLUMBLINE_HOST=0.0.0.0 and PLUMBLINE_API_KEY set, then the same command.
With PLUMBLINE_API_KEY set, every /api request needs the key; the app asks for it once and keeps it in the browser.
"""

import os
import sys
from pathlib import Path

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.responses import FileResponse, JSONResponse
from starlette.routing import Route
from starlette.staticfiles import StaticFiles

from mcp.server.mcpserver.exceptions import ToolError

from plumbline import auth, core, mcp_server
from plumbline.extract import _provider_errors
from plumbline.images import MAX_IMAGES, ImageError, decode_b64
from plumbline.records import load_records

_lock = mcp_server.LOCK  # one shared SQLite connection: one check at a time
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def _bad(msg: str) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=400)


async def project(_: Request) -> JSONResponse:
    rec = load_records(mcp_server.PROJECT)
    return JSONResponse({"name": Path(mcp_server.PROJECT).name,
                         "rooms": [{"room_id": r["room_id"], "name": r["name"], "level": r["level"]} for r in rec.rooms.values()]})


async def check(request: Request) -> JSONResponse:
    # JSON only: a cross-site text/plain POST would skip the browser's CORS preflight and spend model credit
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        return JSONResponse({"error": "Send the photos as application/json."}, status_code=415)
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
        if not isinstance(it, dict):
            return _bad("Each photo must be an object with data and media_type.")
        try:
            images.append(decode_b64(it.get("data"), it.get("media_type") or "missing"))
        except ImageError as e:
            return _bad(str(e))

    def run():
        with _lock:
            r = core.check_photos(images, room_id, mcp_server.PROJECT, mcp_server._ledger(), mcp_server._extractor())
            mcp_server._ledger().save_check(r)
            return r

    try:
        r = await run_in_threadpool(run)
    except _provider_errors():  # network failure or provider error reaching the model
        return JSONResponse({"error": "Could not reach the model service. Try again in a moment."}, status_code=502)
    except ToolError as e:  # e.g. the provider key is not configured
        return JSONResponse({"error": str(e)}, status_code=503)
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


def build_app(key: str | None = None) -> Starlette:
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
    # pages and scripts stay public (no data in them); every /api route needs the key when one is set
    return Starlette(routes=routes, middleware=[Middleware(auth.RequireKey, key=key, prefixes=("/api",))])


app = build_app(auth.configured_key())


def main() -> None:
    import uvicorn

    host = os.environ.get("PLUMBLINE_HOST", "127.0.0.1")
    port = int(os.environ.get("PLUMBLINE_PORT", "8000"))
    if auth.configured_key() is None:
        if not auth.is_loopback(host):
            sys.exit(f"Refusing to listen on {host} without {auth.ENV}. Set a key, or leave PLUMBLINE_HOST unset for laptop-only use.")
        print(f"No {auth.ENV}: the API answers local requests only and refuses tunnelled ones.", file=sys.stderr)
    uvicorn.run(app, host=host, port=port)
