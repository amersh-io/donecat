"""donecat menu-bar app.

A small white cat runs in the macOS menu bar (RunCat style). It keeps a tiny
local HTTP listener open; when something POSTs to it — usually the bundled MCP
server — a giant cat fills the screen as a "done!" alarm.

Run it with:

    python -m donecat.app

Everything AppKit / rumps is imported lazily inside main() so the rest of the
package (the MCP server, tests) imports fine on machines without pyobjc.
"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

from . import DEFAULT_HOST, DEFAULT_PORT

ASSETS = Path(__file__).resolve().parent / "assets"

# Alerts handed from the HTTP thread to the main (AppKit) thread.
_alerts: "queue.Queue[dict]" = queue.Queue()


# --------------------------------------------------------------------------- #
# Local HTTP listener — how the MCP server (or `curl`) pokes the running app.
# --------------------------------------------------------------------------- #
class _Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: dict) -> None:
        payload = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):  # noqa: N802  (stdlib naming)
        if self.path.rstrip("/") in ("/health", "/ping"):
            self._send(200, {"ok": True, "app": "donecat"})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):  # noqa: N802
        if self.path.rstrip("/") != "/alert":
            self._send(404, {"ok": False, "error": "post to /alert"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw or b"{}")
            if not isinstance(data, dict):
                raise ValueError("body must be a JSON object")
        except (ValueError, json.JSONDecodeError) as exc:
            self._send(400, {"ok": False, "error": f"bad json: {exc}"})
            return
        _alerts.put(data)
        self._send(200, {"ok": True})

    def log_message(self, *_args):  # silence the default stderr spam
        return


def _serve(host: str, port: int) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer((host, port), _Handler)
    threading.Thread(target=httpd.serve_forever, name="donecat-http", daemon=True).start()
    return httpd


# --------------------------------------------------------------------------- #
# The giant cat (AppKit). Imported lazily so this stays optional.
# --------------------------------------------------------------------------- #
def _big_cat_image_path(style: str = "draw") -> Optional[str]:
    """Pick the fullscreen cat. style="real" is the photo kitten, else the drawing."""
    real = ("cat-real.png", "cat-real.jpg")
    draw = ("cat-big.png", "cat-big.jpg", "cat-big.jpeg")
    order = (real + draw) if str(style).lower() in ("real", "photo", "photo-real") else (draw + real)
    for name in order:
        p = ASSETS / name
        if p.exists():
            return str(p)
    return None


def _play_sound(name: str = "Hero") -> None:
    path = f"/System/Library/Sounds/{name}.aiff"
    if os.path.exists(path):
        try:
            subprocess.Popen(
                ["afplay", path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass


def show_big_cat(title: str = "", message: str = "", seconds: float = 6.0,
                 sound: bool = True, style: str = "draw") -> None:
    """Fill every screen with the giant cat. Must run on the main thread."""
    from AppKit import (
        NSApp,
        NSBackingStoreBuffered,
        NSBorderlessWindowMask,
        NSColor,
        NSFont,
        NSImage,
        NSImageScaleProportionallyUpOrDown,
        NSImageView,
        NSScreen,
        NSScreenSaverWindowLevel,
        NSTextField,
        NSWindow,
    )
    from Foundation import NSMakeRect

    if sound:
        _play_sound()

    img_path = _big_cat_image_path(style)
    windows = []
    for screen in NSScreen.screens():
        frame = screen.frame()
        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            frame, NSBorderlessWindowMask, NSBackingStoreBuffered, False
        )
        win.setLevel_(NSScreenSaverWindowLevel)
        win.setOpaque_(False)
        # A gentle dim so the cat clearly floats on screen — not a dark box.
        win.setBackgroundColor_(NSColor.colorWithCalibratedWhite_alpha_(0.0, 0.5))
        win.setIgnoresMouseEvents_(False)

        content = win.contentView()
        w = frame.size.width
        h = frame.size.height

        if img_path:
            iv = NSImageView.alloc().initWithFrame_(NSMakeRect(0, 0, w, h))
            iv.setImage_(NSImage.alloc().initWithContentsOfFile_(img_path))
            iv.setImageScaling_(NSImageScaleProportionallyUpOrDown)
            content.addSubview_(iv)

        text = title if not message else (f"{title}\n{message}" if title else message)
        if text:
            label = NSTextField.alloc().initWithFrame_(
                NSMakeRect(0, h * 0.08, w, h * 0.16)
            )
            label.setStringValue_(text)
            label.setBezeled_(False)
            label.setDrawsBackground_(False)
            label.setEditable_(False)
            label.setSelectable_(False)
            label.setAlignment_(1)  # centre
            label.setTextColor_(NSColor.whiteColor())
            label.setFont_(NSFont.boldSystemFontOfSize_(42))
            content.addSubview_(label)

        win.makeKeyAndOrderFront_(None)
        windows.append(win)

    NSApp.activateIgnoringOtherApps_(True)

    def _close():
        for win in windows:
            win.orderOut_(None)

    # Auto-dismiss. (Clicking is handled by the caller's menu "stop"; keeping
    # this simple and reliable beats a custom NSView subclass here.)
    from Foundation import NSTimer
    NSTimer.scheduledTimerWithTimeInterval_repeats_block_(
        max(0.5, float(seconds)), False, lambda _t: _close()
    )


# --------------------------------------------------------------------------- #
# The menu-bar app itself.
# --------------------------------------------------------------------------- #
def _frames() -> list:
    fs = sorted(ASSETS.glob("run_*.png"))
    if fs:
        return [str(p) for p in fs]
    single = ASSETS / "cat-icon.png"
    return [str(single)] if single.exists() else []


def main() -> None:
    import rumps

    class DoneCat(rumps.App):
        def __init__(self):
            super().__init__("donecat", title="🐱", quit_button="Quit")
            self._frames = _frames()
            self._i = 0
            if self._frames:
                self.title = None
                self.icon = self._frames[0]
                self.template = True  # macOS tints it: white on dark, dark on light
            self.menu = ["Test cat", "Running…"]
            self.menu["Running…"].set_callback(None)  # a status line, not clickable

            self._serve()
            # Animate the running cat.
            if len(self._frames) > 1:
                rumps.Timer(self._step, self._interval()).start()
            # Drain alerts coming from the HTTP thread.
            rumps.Timer(self._poll, 0.2).start()

        # -- running animation -------------------------------------------- #
        def _interval(self) -> float:
            """Run faster when the CPU is busy — RunCat's party trick."""
            try:
                import psutil

                busy = psutil.cpu_percent(interval=None)  # 0..100, non-blocking
                return max(0.05, 0.22 - (busy / 100.0) * 0.17)
            except Exception:
                return 0.18

        def _step(self, timer):
            if not self._frames:
                return
            self._i = (self._i + 1) % len(self._frames)
            self.icon = self._frames[self._i]
            timer.interval = self._interval()

        # -- listener / alerts -------------------------------------------- #
        def _serve(self):
            host = os.environ.get("DONECAT_HOST", DEFAULT_HOST)
            port = int(os.environ.get("DONECAT_PORT", DEFAULT_PORT))
            try:
                self._httpd = _serve(host, port)
                self.menu["Running…"].title = f"Listening on {host}:{port}"
            except OSError as exc:
                self.menu["Running…"].title = f"Port {port} busy ({exc.errno})"

        def _poll(self, _timer):
            try:
                while True:
                    data = _alerts.get_nowait()
                    show_big_cat(
                        title=str(data.get("title", "Done!")),
                        message=str(data.get("message", "")),
                        seconds=float(data.get("seconds", 6)),
                        sound=bool(data.get("sound", True)),
                        style=str(data.get("style", os.environ.get("DONECAT_STYLE", "draw"))),
                    )
            except queue.Empty:
                pass

        @rumps.clicked("Test cat")
        def _test(self, _):
            show_big_cat(title="Done!", message="(test)", seconds=4)

    DoneCat().run()


if __name__ == "__main__":
    main()
