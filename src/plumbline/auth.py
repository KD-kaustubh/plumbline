"""Shared-key protection for the web API and the remote MCP endpoint.

PLUMBLINE_API_KEY set: every protected request needs `Authorization: Bearer <key>` (or `X-Plumbline-Key: <key>`).
Not set: local use only. Requests that arrive through a proxy or tunnel are refused, so an open laptop
server is never reachable from the internet by accident.
"""

import hmac
import json
import os

ENV = "PLUMBLINE_API_KEY"
_PROXY_HEADERS = (b"x-forwarded-for", b"forwarded", b"cf-connecting-ip", b"x-real-ip")


def configured_key() -> str | None:
    return os.environ.get(ENV) or None


def _header(scope, name: bytes) -> str | None:
    for k, v in scope.get("headers", []):
        if k == name:
            return v.decode("latin-1")
    return None


def presented_key(scope) -> str | None:
    auth = _header(scope, b"authorization") or ""
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip()
    return _header(scope, b"x-plumbline-key")


def allowed(scope, key: str | None) -> tuple[bool, int, str]:
    """(ok, status, message) for one HTTP request scope."""
    if key is None:
        refuse = (False, 403, f"This server has no access key, so it only answers local requests. Set {ENV} before sharing it.")
        if any(_header(scope, h) is not None for h in _PROXY_HEADERS):
            return refuse
        # DNS rebinding: a web page whose own name resolves to 127.0.0.1 still sends its name as Host
        host = (_header(scope, b"host") or "").strip().lower()
        name = host[1:].split("]")[0] if host.startswith("[") else host.rsplit(":", 1)[0]
        if not is_loopback(name):
            return refuse
        return True, 200, ""
    got = presented_key(scope)
    if got is None or not hmac.compare_digest(got.encode(), key.encode()):
        return False, 401, "Missing or wrong access key."
    return True, 200, ""


class RequireKey:
    """ASGI middleware: guard HTTP requests whose path starts with one of `prefixes`; pass everything else through."""

    def __init__(self, app, key: str | None, prefixes: tuple[str, ...] = ("/",)):
        self.app, self.key, self.prefixes = app, key, prefixes

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith(self.prefixes):
            ok, status, msg = allowed(scope, self.key)
            if not ok:
                body = json.dumps({"error": msg}).encode()
                headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
                if status == 401:
                    headers.append((b"www-authenticate", b'Bearer realm="plumbline"'))
                await send({"type": "http.response.start", "status": status, "headers": headers})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)


def is_loopback(host: str) -> bool:
    return host in ("127.0.0.1", "localhost", "::1")
