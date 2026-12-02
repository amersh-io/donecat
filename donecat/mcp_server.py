"""donecat MCP server.

Exposes a single tool, ``done``, that tells a running donecat menu-bar app to
throw the giant cat on screen. Point an MCP client (Claude Code, Claude Desktop,
…) at this module and call ``done`` when a long job finishes.

    python -m donecat.mcp_server

The app and this server talk over the app's local HTTP listener
(``DONECAT_HOST`` / ``DONECAT_PORT``, default 127.0.0.1:8787), so they can live
in different processes — the app stays resident, the MCP server is spawned by
the client.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from . import DEFAULT_HOST, DEFAULT_PORT

# FastMCP (mcp 1.x) was renamed to MCPServer (mcp 2.x); support both.
try:
    from mcp.server.fastmcp import FastMCP as _Server
except ImportError:  # pragma: no cover - depends on installed mcp version
    try:
        from mcp.server.mcpserver import MCPServer as _Server
    except ImportError as exc:
        raise SystemExit(
            "The 'mcp' package is required: pip install 'mcp'"
        ) from exc

mcp = _Server("donecat")


def _endpoint() -> str:
    host = os.environ.get("DONECAT_HOST", DEFAULT_HOST)
    port = os.environ.get("DONECAT_PORT", str(DEFAULT_PORT))
    return f"http://{host}:{port}/alert"


def _post(payload: dict) -> dict:
    req = urllib.request.Request(
        _endpoint(),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read() or b"{}")


# Plain implementations (easy to unit-test); the MCP tools below just wrap them.
def do_done(message: str = "", title: str = "Done!", seconds: float = 6.0,
            style: str = "draw") -> str:
    try:
        _post({"title": title, "message": message, "seconds": seconds, "style": style})
        return f"🐱 donecat shown: {title} {message}".strip()
    except urllib.error.URLError as exc:
        return (
            "Could not reach the donecat app — is it running? "
            f"Start it with `python -m donecat.app`. ({exc})"
        )


def do_ping() -> str:
    host = os.environ.get("DONECAT_HOST", DEFAULT_HOST)
    port = os.environ.get("DONECAT_PORT", str(DEFAULT_PORT))
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/health", timeout=3) as resp:
            json.loads(resp.read() or b"{}")
        return f"donecat is up on {host}:{port}"
    except urllib.error.URLError as exc:
        return f"donecat is not reachable on {host}:{port} ({exc})"


@mcp.tool()
def done(message: str = "", title: str = "Done!", seconds: float = 6.0,
         style: str = "draw") -> str:
    """Throw the giant cat on screen as a 'task finished' alarm.

    Args:
        message: optional line under the title (e.g. what finished).
        title: big headline, defaults to "Done!".
        seconds: how long the cat stays before it fades out.
        style: "draw" for the illustrated cat (default) or "real" for the photo kitten.
    """
    return do_done(message=message, title=title, seconds=seconds, style=style)


@mcp.tool()
def ping() -> str:
    """Check whether the donecat menu-bar app is running and listening."""
    return do_ping()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
