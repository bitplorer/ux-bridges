"""A real page: ux-channel's /action, the adapter and Chrome. Only the CDN is answered from a file."""
from __future__ import annotations

import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urljoin

import pytest
import uvicorn
from websockets.sync.client import connect

from scripts import chrome_floor


@pytest.fixture(scope="session")
def npm() -> Path:
    """The folder ``node_modules`` with the pinned libraries, see CONTRIBUTING.md."""
    folder = os.environ.get("UX_BRIDGES_NPM")
    assert folder, "UX_BRIDGES_NPM is not set, see CONTRIBUTING.md"
    return Path(folder)


@pytest.fixture(scope="session")
def serve():
    """Runs an ASGI app and returns its address."""
    running = []

    def start(app) -> str:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        running.append((server, thread))
        until(lambda: server.started, "the server started")
        return f"http://127.0.0.1:{port}/"

    yield start
    for server, thread in running:
        server.should_exit = True
        thread.join(timeout=5)


def until(check, what: str, seconds: float = 15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.02)
    raise AssertionError(f"never: {what}")


class Chrome:
    def __init__(self) -> None:
        assert chrome_floor.main(["chrome_floor"]) == 0, "Chrome 155 or newer is needed"
        self.files: dict[str, bytes | None] = {}  # address of a CDN -> its answer, None: no network
        self.asked: list[str] = []  # addresses outside the page's own server
        self.profile = tempfile.mkdtemp(prefix="ux-bridges-")
        self.proc = subprocess.Popen(
            [chrome_floor.find_chrome(), "--headless=new", "--disable-gpu", "--no-sandbox", "--disable-dev-shm-usage",
             "--no-first-run", "--remote-debugging-port=0", f"--user-data-dir={self.profile}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        port_file = Path(self.profile, "DevToolsActivePort")
        port, path = until(lambda: port_file.is_file() and len(lines := port_file.read_text().split()) == 2 and lines,
                           "Chrome opened its port")
        self.socket = connect(f"ws://127.0.0.1:{port}{path}", max_size=8_000_000)
        self.ws = self.socket.__enter__()
        self.last = 0
        self.session = None

    def call(self, method: str, **params):
        number = self._send(method, params)
        while True:
            message = json.loads(self.ws.recv(timeout=30))
            if message.get("method") == "Fetch.requestPaused":
                self._answer(message["params"])
            if message.get("id") == number:
                assert "error" not in message, message
                return message["result"]

    def _send(self, method: str, params: dict) -> int:
        self.last += 1
        session = {"sessionId": self.session} if self.session else {}
        self.ws.send(json.dumps({"id": self.last, "method": method, "params": params, **session}))
        return self.last

    def _answer(self, paused: dict) -> None:
        url, request = paused["request"]["url"], {"requestId": paused["requestId"]}
        if url.startswith(self.own):
            self._send("Fetch.continueRequest", request)
            return
        self.asked.append(url)
        body = self.files.get(url)
        if body is None:
            self._send("Fetch.failRequest", {**request, "errorReason": "InternetDisconnected"})
            return
        headers = [{"name": "content-type", "value": "application/javascript"},
                   {"name": "access-control-allow-origin", "value": "*"}]
        self._send("Fetch.fulfillRequest", {**request, "responseCode": 200, "responseHeaders": headers,
                                            "body": base64.b64encode(body).decode()})

    def open(self, url: str) -> None:
        """A new tab without anything of the last one."""
        self.session = None
        context = self.call("Target.createBrowserContext")["browserContextId"]
        target = self.call("Target.createTarget", url="about:blank", browserContextId=context)["targetId"]
        self.session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        self.own, self.asked = urljoin(url, "/"), []
        self.call("Fetch.enable", patterns=[{"urlPattern": "*"}])
        self.call("Page.enable")
        self.call("Page.addScriptToEvaluateOnNewDocument",
                  source="addEventListener('error', (ev) => { window.refused = ev.target.src; }, true)")
        self.call("Page.navigate", url=url)
        self.until("document.readyState === 'complete' && window.uxBridge && location.href !== 'about:blank'")

    def ev(self, expression: str):
        found = self.call("Runtime.evaluate", expression=expression, returnByValue=True, awaitPromise=True)
        assert "exceptionDetails" not in found, (expression, found)
        return found["result"].get("value")

    def until(self, expression: str) -> None:
        until(lambda: self.ev(f"!!({expression})"), expression)

    def key(self, name: str, *, alt: bool = False) -> None:
        code = {"ArrowUp": 38, "ArrowRight": 39, "ArrowLeft": 37, "ArrowDown": 40, "Enter": 13}[name]
        for kind in ("rawKeyDown", "keyUp"):
            self.call("Input.dispatchKeyEvent", type=kind, key=name, code=name, windowsVirtualKeyCode=code,
                      modifiers=1 if alt else 0)

    def drag(self, start: str, end: str, *, pointer: str = "mouse", drop: bool = True) -> None:
        """From the middle of one element to the lower part of another."""
        (x, y), (to_x, to_y) = (self.ev(
            f"(() => {{ const b = document.querySelector({json.dumps(css)}).getBoundingClientRect();"
            f" return [b.x + b.width / 2, b.y + b.height * {part}]; }})()") for css, part in ((start, 0.5), (end, 0.8)))
        self.point(pointer, "down", x, y)
        for step in range(1, 9):
            self.point(pointer, "move", x + (to_x - x) * step / 8, y + (to_y - y) * step / 8)
        self.place = (to_x, to_y)
        if drop:
            self.drop(pointer)

    def drop(self, pointer: str) -> None:
        self.point(pointer, "up", *self.place)

    def point(self, pointer: str, what: str, x: float, y: float) -> None:
        if pointer == "touch":
            kind = {"down": "touchStart", "move": "touchMove", "up": "touchEnd"}[what]
            self.call("Input.dispatchTouchEvent", type=kind, touchPoints=[] if what == "up" else [{"x": x, "y": y}])
        else:
            kind = {"down": "mousePressed", "move": "mouseMoved", "up": "mouseReleased"}[what]
            self.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left",
                      buttons=int(what != "up"), clickCount=int(what != "move"))
        self.ev("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")

    def close(self) -> None:
        self.session = None
        try:
            self.call("Browser.close")
            self.socket.__exit__(None, None, None)
            self.proc.wait(timeout=10)
        except Exception as error:  # the browser must not outlive the tests
            print("Chrome did not close by itself:", error, file=sys.stderr)
            self.proc.kill()
            self.proc.wait(timeout=10)
        shutil.rmtree(self.profile, ignore_errors=True)


@pytest.fixture(scope="session")
def chrome():
    browser = Chrome()
    try:
        yield browser
    finally:
        browser.close()
