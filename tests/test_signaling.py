"""The listener/queue path and the MCP tool, tested without any GUI."""
import json
import os
import urllib.error
import urllib.request

import pytest

from donecat import app


def _free_port() -> int:
    import socket

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture()
def listener():
    port = _free_port()
    httpd = app._serve("127.0.0.1", port)
    try:
        yield port
    finally:
        httpd.shutdown()


def _post(port: int, body) -> int:
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/alert",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=3) as resp:
        return resp.status


def test_health(listener):
    with urllib.request.urlopen(f"http://127.0.0.1:{listener}/health", timeout=3) as r:
        assert json.loads(r.read())["ok"] is True


def test_alert_lands_in_queue(listener):
    # drain anything stray first
    while not app._alerts.empty():
        app._alerts.get_nowait()
    assert _post(listener, {"title": "Done!", "message": "hi", "seconds": 2}) == 200
    got = app._alerts.get(timeout=2)
    assert got["title"] == "Done!" and got["message"] == "hi"


def test_bad_json_is_400(listener):
    with pytest.raises(urllib.error.HTTPError) as exc:
        _post(listener, b"not json")
    assert exc.value.code == 400


def test_mcp_tool_posts(listener):
    mcp_server = pytest.importorskip("donecat.mcp_server")
    os.environ["DONECAT_PORT"] = str(listener)
    while not app._alerts.empty():
        app._alerts.get_nowait()
    msg = mcp_server.do_done(message="green", title="Build done", seconds=3)
    assert "donecat shown" in msg
    got = app._alerts.get(timeout=2)
    assert got["title"] == "Build done" and got["message"] == "green"
