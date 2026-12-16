"""Shared helpers for the curldiff acceptance tests."""

import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TtyBuffer(io.StringIO):
    """A stdout stub that reports itself as a terminal."""

    def isatty(self):
        return True


def cli_env():
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
    env["PYTHONUTF8"] = "1"
    return env


def run_cli(args, cwd=None, timeout=30, env=None):
    merged = cli_env()
    if env:
        merged.update(env)
    return subprocess.run(
        [sys.executable, "-m", "curldiff"] + list(args),
        cwd=str(cwd or ROOT),
        env=merged,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class _FixtureHandler(BaseHTTPRequestHandler):
    def _handle(self):
        owner = self.server.owner
        if owner.delay:
            time.sleep(owner.delay)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        owner.requests.append({
            "method": self.command,
            "path": self.path,
            "headers": dict(self.headers.items()),
            "body": body.decode("utf-8", "replace"),
        })
        raw = owner.raw_body if owner.raw_body is not None else json.dumps(owner.payload).encode("utf-8")
        self.send_response(owner.status)
        headers = {"Content-Type": "application/json"}
        headers.update(owner.headers)
        for name, value in headers.items():
            self.send_header(name, str(value))
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_PATCH = _handle
    do_DELETE = _handle

    def log_message(self, format, *args):
        return


class FixtureServer:
    """Tiny loopback JSON server used by replay and serve tests."""

    def __init__(self, payload=None, status=200, raw_body=None, headers=None, delay=0):
        self.payload = {"ok": True} if payload is None else payload
        self.status = status
        self.raw_body = raw_body
        self.headers = dict(headers or {})
        self.delay = delay
        self.requests = []
        self._httpd = None
        self._thread = None

    def __enter__(self):
        return self.start()

    def __exit__(self, exc_type, exc, tb):
        self.stop()

    def start(self):
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), _FixtureHandler)
        httpd.daemon_threads = True
        httpd.owner = self
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self._httpd.server_address[1]

    def stop(self):
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            if self._thread is not None:
                self._thread.join(timeout=5)
            self._httpd = None
