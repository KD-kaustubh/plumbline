# Using Plumbline over MCP

Plumbline is an MCP server built on the official Python SDK (`mcp` 2.x, `MCPServer`). It exposes six tools with JSON input and output schemas.

## Local: stdio (default)

```bash
uv run --env-file .env plumbline-mcp
```

Claude Code:

```bash
claude mcp add plumbline -- uv run --directory /path/to/plumbline --env-file .env plumbline-mcp
```

Any client that launches a stdio server: command `uv`, args `["run", "--directory", "/path/to/plumbline", "--env-file", ".env", "plumbline-mcp"]`.

Over stdio both photo tools work: `check_photos` (local file paths) and `check_images` (base64).

## Remote: Streamable HTTP (opt-in)

```bash
# .env must contain PLUMBLINE_API_KEY=<long random string>
uv run --env-file .env plumbline-mcp --http                       # http://127.0.0.1:8765/mcp
uv run --env-file .env plumbline-mcp --http --host 0.0.0.0 --port 8765   # listen on the network (put TLS in front)
```

- The server refuses to start in HTTP mode without `PLUMBLINE_API_KEY`.
- Every request needs `Authorization: Bearer <PLUMBLINE_API_KEY>`; anything else gets HTTP 401.
- On 127.0.0.1 the SDK's DNS-rebinding protection is on (only localhost Host/Origin headers are accepted).
- Over HTTP, `check_photos` is refused: a remote caller can never make the server read its files. Send photos with `check_images`.
- The request body limit is raised to fit six 10 MB photos in base64.

Python client example (SDK 2.x):

```python
import asyncio, base64
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

async def main():
    http = create_mcp_http_client(headers={"Authorization": "Bearer <key>"})
    async with Client(streamable_http_client("http://127.0.0.1:8765/mcp", http_client=http)) as c:
        print([t.name for t in (await c.list_tools()).tools])
        photo = base64.b64encode(open("nameplate.jpg", "rb").read()).decode()
        r = await c.call_tool("check_images", {"images": [{"data": photo}], "room_id": "L3-PR-02"})
        print(r.structured_content["verdicts"])

asyncio.run(main())
```

Status: remote mode is covered by automated tests that run a real HTTP server on 127.0.0.1 and talk to it with the SDK client (`tests/test_mcp_protocol.py`). It has not yet been exercised across two machines.

## Tools

| Tool | Input | Output | Notes |
|---|---|---|---|
| `check_images` | `images: [{data, media_type?}]`, `room_id?` | `CheckResult` | 1–6 photos, each ≤ 10 MB, JPEG/PNG/WebP/GIF; the type is read from the bytes |
| `check_photos` | `image_paths: [str]`, `room_id?` | `CheckResult` | stdio only |
| `get_check` | `check_id` | `StoredCheck` (`CheckResult` + `at` + `worst`) | error if no such check |
| `recent_checks` | `limit` (1–200, default 20) | `[StoredCheck]` | newest first |
| `ledger_status` | `po_id` | `[{po_ref, model, ordered, received, status}]` | empty list for an unknown PO |
| `list_open_flags` | none | `[ItemVerdict]` | latest verdict per item that is not `MATCH` |

The schemas are in `src/plumbline/schema.py` and are published to clients through `tools/list` (`inputSchema` and `outputSchema`). A complete `CheckResult`: [`example-result.json`](example-result.json).

### Reading a CheckResult

- `verdicts[]`: one per item. `status` is the backend code; `findings[].evidence[]` cites where each statement came from (`role`: observed / expected / derived). `needs_human: true` means a person must decide.
- `confidence` = `extraction_confidence` (model's own, uncalibrated) × `match_score` (record match). Under 0.75 the item is `CANNOT_MATCH`.
- `actions[]`: drafts only, `requires_approval: true`.
- `calls[]`: per photo, whether the reading was cached, which provider and model answered, `fallback_from`, tokens, cost (`null` when unknown) and duration.

## Errors

Tool errors come back as `is_error: true` with a plain message, for example:

| Situation | Message (start) |
|---|---|
| malformed base64 | `A photo could not be decoded (invalid base64).` |
| not an image | `A photo is not a JPEG, PNG, WebP or GIF image.` |
| wrong declared type | `Photos must be JPEG, PNG, WebP or GIF.` |
| too large | `Each photo must be under 10 MB.` |
| 0 or more than 6 photos | `Send between 1 and 6 photos.` |
| path over HTTP | `File paths are not accepted over the remote endpoint…` |
| unknown check | `No check with id '…'.` |
| provider down | `The model service could not be reached or rejected the request…` |
| provider key missing | `The model provider is not configured: set AIPIPE_TOKEN.` |
| ledger failure | `The site ledger could not be read or written.` |

No stack traces or secrets are returned; details stay in the server log.

## Tests

`uv run pytest tests/test_mcp_protocol.py` runs the protocol tests: in-memory JSON-RPC, a real stdio subprocess of the `plumbline-mcp` entry point, and a real Streamable HTTP server with key checks. They use a test extractor, so they make no model calls.
