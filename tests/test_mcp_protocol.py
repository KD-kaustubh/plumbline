"""MCP over the real protocol (JSON-RPC), not direct function calls: in-memory, stdio subprocess and Streamable HTTP."""

import base64
import os
import socket
import sys
import threading
import time

import anyio
import httpx2 as httpx
import pytest
import uvicorn
from conftest import ALPHA, plate, png
from mcp import Client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

from plumbline import mcp_server
from plumbline.extract import FakeExtractor, sha256
from plumbline.ledger import Ledger

PLATE = png(b"ch2-plate")
NEW_TOOLS = {"check_images", "get_check", "recent_checks"}
OLD_TOOLS = {"check_photos", "ledger_status", "list_open_flags"}


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def text(result) -> str:
    return " ".join(getattr(c, "text", "") for c in result.content)


@pytest.fixture
def state(tmp_path, monkeypatch):
    fx = FakeExtractor({sha256(PLATE): plate("ATC-0910-W", "CH-2")})
    st = {"ledger": Ledger(tmp_path / "l.db"), "extractor": fx}
    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "_state", st)
    return st


def test_in_memory_discovery_check_and_retrieval(state, tmp_path):
    async def go():
        async with Client(mcp_server.server) as c:
            assert c.server_info.name == "plumbline" and "CANNOT_MATCH" in c.instructions
            tools = {t.name: t for t in (await c.list_tools()).tools}
            assert OLD_TOOLS | NEW_TOOLS == set(tools)
            ci = tools["check_images"]
            assert ci.input_schema["required"] == ["images"]
            assert {"check_id", "verdicts", "actions", "calls"} <= set(ci.output_schema["properties"])
            assert {"at", "worst"} <= set(tools["get_check"].output_schema["properties"])

            r = await c.call_tool("check_images", {"images": [{"data": b64(PLATE)}], "room_id": "L3-PR-02"})
            assert not r.is_error
            res = r.structured_content
            v = res["verdicts"][0]
            assert v["status"] == "WRONG_LOCATION" and v["needs_human"] is False
            assert res["calls"][0]["provider"] == "fake" and res["calls"][0]["cached"] is False
            assert {e["role"] for f in v["findings"] for e in f["evidence"]} == {"observed", "expected"}
            assert all(a["requires_approval"] for a in res["actions"])

            got = (await c.call_tool("get_check", {"check_id": res["check_id"]})).structured_content
            assert got["check_id"] == res["check_id"] and got["worst"] == "WRONG_LOCATION" and got["at"]
            recent = (await c.call_tool("recent_checks", {"limit": 5})).structured_content["result"]
            assert [x["check_id"] for x in recent] == [res["check_id"]]

            # the same photo again: read from the ledger cache, no model call
            again = (await c.call_tool("check_images", {"images": [{"data": b64(PLATE)}], "room_id": "L4-PR-01"})).structured_content
            assert again["calls"][0]["cached"] is True and again["verdicts"][0]["status"] == "MATCH"

            # the original tools still work through the protocol
            img = tmp_path / "plate.png"
            img.write_bytes(PLATE)
            old = await c.call_tool("check_photos", {"image_paths": [str(img)], "room_id": "L4-PR-01"})
            assert not old.is_error and old.structured_content["verdicts"][0]["status"] == "MATCH"
            assert (await c.call_tool("list_open_flags", {})).structured_content["result"] == []
            assert (await c.call_tool("ledger_status", {"po_id": "PO-4473"})).structured_content["result"][0]["po_ref"] == "PO-4473#L1"

    anyio.run(go)
    assert state["extractor"].calls == 1


@pytest.mark.parametrize("args, msg", [
    ({"images": [{"data": "%%%not-base64"}]}, "invalid base64"),
    ({"images": [{"data": b64(b"just some text")}]}, "not a JPEG, PNG, WebP or GIF"),
    ({"images": [{"data": b64(PLATE), "media_type": "text/html"}]}, "must be JPEG, PNG, WebP or GIF"),
    ({"images": []}, "between 1 and 6"),
    ({"images": [{"data": b64(PLATE)}] * 7}, "between 1 and 6"),
])
def test_in_memory_bad_images_get_clear_errors(state, args, msg):
    async def go():
        async with Client(mcp_server.server) as c:
            r = await c.call_tool("check_images", args)
            assert r.is_error and msg in text(r)

    anyio.run(go)
    assert state["extractor"].calls == 0


def test_in_memory_missing_records_and_paths_get_clear_errors(state, tmp_path):
    async def go():
        async with Client(mcp_server.server) as c:
            r = await c.call_tool("get_check", {"check_id": "nope"})
            assert r.is_error and "No check with id 'nope'" in text(r)
            r = await c.call_tool("recent_checks", {"limit": 0})
            assert r.is_error and "between 1 and 200" in text(r)
            r = await c.call_tool("check_photos", {"image_paths": [str(tmp_path / "missing.jpg")]})
            assert r.is_error and "Not a file" in text(r)
            bad = tmp_path / "notes.txt"
            bad.write_text("x")
            r = await c.call_tool("check_photos", {"image_paths": [str(bad)]})
            assert r.is_error and "not a JPEG" in text(r)

    anyio.run(go)


def test_provider_failure_is_a_clear_tool_error(state):
    class Down:
        model, provider = "down", "fake"

        def __call__(self, image, media_type):
            raise OSError("connection refused")

    state["extractor"] = Down()

    async def go():
        async with Client(mcp_server.server) as c:
            r = await c.call_tool("check_images", {"images": [{"data": b64(PLATE)}]})
            assert r.is_error and "model service could not be reached" in text(r)
            assert "connection refused" not in text(r)

    anyio.run(go)


def test_stdio_subprocess_handshake_and_tools(tmp_path):
    """The real `plumbline-mcp` entry point over stdio, as Claude Code or Amber would launch it. No model call."""
    env = {**os.environ, "PLUMBLINE_PROJECT": str(ALPHA), "PLUMBLINE_LEDGER": str(tmp_path / "l.db"), "PYTHONIOENCODING": "utf-8"}
    params = StdioServerParameters(command=sys.executable, args=["-c", "from plumbline.mcp_server import main; main()"], env=env)

    async def go():
        async with Client(params) as c:
            names = {t.name for t in (await c.list_tools()).tools}
            assert OLD_TOOLS | NEW_TOOLS == names
            rows = (await c.call_tool("ledger_status", {"po_id": "PO-4473"})).structured_content["result"]
            assert len(rows) == 4 and rows[0]["ordered"] == 6
            r = await c.call_tool("check_images", {"images": [{"data": b64(b"not an image")}]})
            assert r.is_error and "not a JPEG" in text(r)

    anyio.run(go)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def http_server(state):
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(mcp_server.http_app("test-key"), host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/mcp"
    srv.should_exit = True
    t.join(5)


def test_http_requires_the_key(http_server):
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}
    hdrs = {"Accept": "application/json, text/event-stream"}
    assert httpx.post(http_server, json=init, headers=hdrs).status_code == 401
    assert httpx.post(http_server, json=init, headers={**hdrs, "Authorization": "Bearer wrong"}).status_code == 401
    r = httpx.post(http_server, json=init, headers={**hdrs, "Authorization": "Bearer wrong"})
    assert "test-key" not in r.text and r.headers["www-authenticate"].startswith("Bearer")


def test_http_remote_agent_checks_and_retrieves(http_server):
    async def go():
        transport = streamable_http_client(http_server, http_client=create_mcp_http_client(headers={"Authorization": "Bearer test-key"}))
        async with Client(transport) as c:
            assert OLD_TOOLS | NEW_TOOLS == {t.name for t in (await c.list_tools()).tools}
            r = await c.call_tool("check_images", {"images": [{"data": b64(PLATE), "media_type": "image/png"}], "room_id": "L3-PR-02"})
            assert not r.is_error and r.structured_content["verdicts"][0]["status"] == "WRONG_LOCATION"
            got = await c.call_tool("get_check", {"check_id": r.structured_content["check_id"]})
            assert got.structured_content["worst"] == "WRONG_LOCATION"
            # a remote caller can never make the server read its local files
            r = await c.call_tool("check_photos", {"image_paths": ["C:/Windows/win.ini"]})
            assert r.is_error and "not accepted over the remote endpoint" in text(r)

    anyio.run(go)


def test_http_mode_refuses_to_start_without_a_key(monkeypatch):
    monkeypatch.delenv("PLUMBLINE_API_KEY", raising=False)
    with pytest.raises(SystemExit) as e:
        mcp_server.main(["--http"])
    assert "PLUMBLINE_API_KEY" in str(e.value)
