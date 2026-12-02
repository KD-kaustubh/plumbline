import asyncio
import inspect

import pytest
from conftest import ALPHA, plate, png
from mcp.server.mcpserver.exceptions import ToolError

from plumbline import mcp_server
from plumbline.extract import FakeExtractor, sha256
from plumbline.ledger import Ledger
from plumbline.schema import CheckResult


def _run(x):
    return asyncio.run(x) if inspect.iscoroutine(x) else x


@pytest.fixture
def server(tmp_path, monkeypatch):
    img = tmp_path / "ch2.png"
    img.write_bytes(png(b"plate-bytes"))
    fx = FakeExtractor({sha256(png(b"plate-bytes")): plate("ATC-0910-W", "CH-2")})
    monkeypatch.setattr(mcp_server, "PROJECT", ALPHA)
    monkeypatch.setattr(mcp_server, "_state", {"ledger": Ledger(tmp_path / "l.db"), "extractor": fx})
    return img


def test_tools_registered():
    names = {t.name for t in _run(mcp_server.server.list_tools())}
    assert names == {"check_photos", "ledger_status", "list_open_flags", "check_images", "get_check", "recent_checks"}


def test_check_photos_tool_then_open_flags(server):
    r = mcp_server.check_photos([str(server)], "L3-PR-02")
    assert CheckResult.model_validate(r.model_dump()).verdicts[0].status == "WRONG_LOCATION"
    flags = mcp_server.list_open_flags()
    assert [f.status for f in flags] == ["WRONG_LOCATION"]


def test_later_match_clears_flag(server):
    mcp_server.check_photos([str(server)], "L3-PR-02")
    mcp_server.check_photos([str(server)], "L4-PR-01")
    assert mcp_server.list_open_flags() == []


def test_ledger_status_reports_each_line(server):
    rows = mcp_server.ledger_status("PO-4473")
    assert [r["po_ref"] for r in rows] == ["PO-4473#L1", "PO-4473#L2", "PO-4473#L3", "PO-4473#L4"]
    assert rows[0] == {"po_ref": "PO-4473#L1", "model": "VP-PDU300", "ordered": 6, "received": 0, "status": "SHORT"}


def test_rejects_bad_paths(server, tmp_path):
    with pytest.raises(ToolError):
        mcp_server.check_photos([str(tmp_path / "missing.jpg")])
    bad = tmp_path / "notes.txt"
    bad.write_text("x")
    with pytest.raises(ToolError):
        mcp_server.check_photos([str(bad)])
