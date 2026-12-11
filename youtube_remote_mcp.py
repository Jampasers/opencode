"""Authenticated Streamable HTTP bridge for the upstream YouTube Studio MCP.

Run only behind a trusted HTTPS tunnel/reverse proxy. The ASGI app binds to
127.0.0.1 in scripts/start-youtube-remote.ps1; it is not a public web server.
"""

from __future__ import annotations

import hmac
import os
from pathlib import Path

from dotenv import load_dotenv

# Load the bridge secret before importing youtube_mcp.server: that module
# constructs its OAuth client at import time.
REMOTE_ENV = Path.home() / ".youtube-mcp" / "remote.env"
load_dotenv(REMOTE_ENV, override=False)

from mcp.server.transport_security import TransportSecuritySettings  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402
from youtube_mcp.server import mcp  # noqa: E402

ACCESS_TOKEN = os.environ.get("YOUTUBE_MCP_ACCESS_TOKEN", "")
if len(ACCESS_TOKEN) < 40:
    raise RuntimeError(
        f"YOUTUBE_MCP_ACCESS_TOKEN is missing or too short. "
        f"Run scripts/setup-youtube-mcp.ps1 first; expected {REMOTE_ENV}."
    )

# Claude's remote connector uses one JSON Streamable HTTP endpoint. Stateless
# mode allows requests through a reverse proxy without sticky sessions.
mcp.settings.stateless_http = True
mcp.settings.json_response = True

# The bridge is bound to loopback and exposed only through Cloudflare Tunnel.
# The tunnel URL is dynamic for Quick Tunnels, so use bearer authentication as
# the public gate instead of a static Host allowlist. Do not bind uvicorn to
# 0.0.0.0 or expose port 8000 directly to the Internet.
mcp.settings.transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=False
)

mcp_app = mcp.streamable_http_app()
EXPECTED_AUTHORIZATION = f"Bearer {ACCESS_TOKEN}".encode("ascii")


class BearerTokenGate:
    """ASGI middleware requiring a constant-time checked Bearer token."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        supplied = headers.get(b"authorization", b"")
        if not hmac.compare_digest(supplied, EXPECTED_AUTHORIZATION):
            response = JSONResponse(
                {"error": "Unauthorized"},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await response(scope, receive, send)
            return

        await self.app(scope, receive, send)


app = BearerTokenGate(mcp_app)
