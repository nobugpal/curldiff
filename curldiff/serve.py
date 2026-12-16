"""Minimal local web UI and JSON API for curldiff."""

import ipaddress
import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .errors import CurldiffError
from .replay import replay_request

MAX_BODY_BYTES = 1024 * 1024

PAGE_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>curldiff</title>
<style>
  :root { color-scheme: light; --ink: #1f2937; --muted: #6b7280; --line: #d1d5db; --bg: #f8fafc; --card: #ffffff; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.5 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--ink); background: var(--bg); }
  main { max-width: 1100px; margin: 0 auto; padding: 32px 20px 48px; }
  h1 { margin: 0; font-size: 28px; letter-spacing: -0.02em; }
  .tagline { margin: 4px 0 24px; color: var(--muted); }
  label { display: block; margin-bottom: 6px; font-weight: 600; }
  textarea { width: 100%; min-height: 120px; padding: 12px; font: 13px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; border: 1px solid var(--line); border-radius: 8px; background: var(--card); color: var(--ink); resize: vertical; }
  .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 10px; }
  #ignore { flex: 1 1 220px; min-width: 0; padding: 9px 10px; border: 1px solid var(--line); border-radius: 8px; font: inherit; background: var(--card); color: var(--ink); }
  .check { display: flex; align-items: center; gap: 6px; margin: 0; font-weight: 400; white-space: nowrap; }
  button { padding: 9px 20px; border: 0; border-radius: 8px; background: #111827; color: #fff; font: 600 15px/1.2 inherit; cursor: pointer; }
  button:disabled { opacity: 0.6; cursor: wait; }
  #status { min-height: 22px; margin: 16px 0 8px; color: var(--muted); }
  #status.error { color: #b91c1c; }
  .panel { border: 1px solid var(--line); border-radius: 10px; background: var(--card); overflow: hidden; }
  .columns { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; background: var(--line); }
  .columns h2 { margin: 0; padding: 10px 12px; font-size: 13px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); background: var(--card); }
  .diff-row { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; background: var(--line); border-top: 1px solid var(--line); }
  .diff-row:first-child { border-top: 0; }
  .diff-row > div { padding: 10px 12px; min-width: 0; white-space: pre-wrap; overflow-wrap: anywhere; font: 13px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; background: var(--card); }
  .diff-row.added .new { background: #dcfce7; }
  .diff-row.removed .old { background: #fee2e2; }
  .diff-row.changed .old, .diff-row.changed .new { background: #fef9c3; }
  .diff-row .empty { color: #9ca3af; }
  @media (max-width: 640px) { .columns, .diff-row { grid-template-columns: 1fr; } .columns h2:nth-child(2) { display: none; } }
</style>
</head>
<body>
<main>
  <header>
    <h1>curldiff</h1>
    <p class="tagline">No login. No cloud. Zero collection setup.</p>
  </header>
  <section>
    <label for="curl">Paste a curl command</label>
    <textarea id="curl" spellcheck="false" placeholder="curl -X POST 'http://localhost:3000/api/items' -H 'Content-Type: application/json' -d '{&quot;a&quot;: 1}'"></textarea>
    <div class="controls">
      <input id="ignore" type="text" placeholder="ignore fields (comma-separated)" aria-label="Ignore fields">
      <label class="check"><input id="save" type="checkbox"> Overwrite baseline</label>
      <button id="replay" type="button">Replay</button>
    </div>
  </section>
  <p id="status" role="status" aria-live="polite"></p>
  <section class="panel" aria-label="Response diff">
    <div class="columns"><h2>Baseline</h2><h2>Current</h2></div>
    <div id="diff"></div>
  </section>
</main>
<script>
(function () {
  "use strict";
  var curlInput = document.getElementById("curl");
  var ignoreInput = document.getElementById("ignore");
  var saveInput = document.getElementById("save");
  var replayButton = document.getElementById("replay");
  var statusEl = document.getElementById("status");
  var diffEl = document.getElementById("diff");

  function pretty(value) {
    if (typeof value === "string") return value;
    var text = JSON.stringify(value, null, 2);
    return text === undefined ? String(value) : text;
  }

  function makeCell(className, text) {
    var cell = document.createElement("div");
    cell.className = className;
    if (text === null) {
      cell.textContent = "—";
      cell.classList.add("empty");
    } else {
      cell.textContent = text;
    }
    return cell;
  }

  function renderDiff(entries) {
    diffEl.replaceChildren();
    if (!entries.length) {
      statusEl.textContent = "No differences";
      statusEl.className = "";
      return;
    }
    statusEl.textContent = entries.length + (entries.length === 1 ? " change" : " changes");
    statusEl.className = "";
    entries.forEach(function (entry) {
      var path = entry.path || "$";
      var row = document.createElement("div");
      var oldText = null;
      var newText = null;
      var kind = "changed";
      if (entry.type === "added") {
        kind = "added";
        newText = "added " + path + "\\n" + pretty(entry.value);
      } else if (entry.type === "removed") {
        kind = "removed";
        oldText = "removed " + path + "\\n" + pretty(entry.value);
      } else if (entry.type === "type_changed") {
        oldText = "type_changed " + path + "\\n" + entry.from_type;
        newText = "type_changed " + path + "\\n" + entry.to_type;
      } else {
        oldText = "value_changed " + path + "\\n" + pretty(entry.from);
        newText = "value_changed " + path + "\\n" + pretty(entry.to);
      }
      row.className = "diff-row " + kind;
      row.appendChild(makeCell("old", oldText));
      row.appendChild(makeCell("new", newText));
      diffEl.appendChild(row);
    });
  }

  async function replay() {
    var curl = curlInput.value.trim();
    if (!curl) {
      statusEl.textContent = "Paste a curl command first.";
      statusEl.className = "error";
      return;
    }
    replayButton.disabled = true;
    replayButton.textContent = "Replaying…";
    statusEl.textContent = "Running request…";
    statusEl.className = "";
    try {
      var response = await fetch("/api/replay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ curl: curl, ignore: ignoreInput.value, save: saveInput.checked })
      });
      var data = await response.json();
      if (data.error || data.status === 2) {
        statusEl.textContent = data.error || "Request failed";
        statusEl.className = "error";
        diffEl.replaceChildren();
      } else if (data.baseline_saved) {
        statusEl.textContent = "baseline saved";
        statusEl.className = "";
        diffEl.replaceChildren();
      } else {
        renderDiff(data.diff || []);
      }
    } catch (err) {
      statusEl.textContent = "Request failed: " + err;
      statusEl.className = "error";
    } finally {
      replayButton.disabled = false;
      replayButton.textContent = "Replay";
    }
  }

  replayButton.addEventListener("click", replay);
  curlInput.addEventListener("keydown", function (event) {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      replay();
    }
  });
})();
</script>
</body>
</html>
"""


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _Server6(_Server):
    address_family = socket.AF_INET6


def _host_header_allowed(value):
    if not value:
        return False
    host = value.strip().lower()
    if host.startswith("["):
        end = host.find("]")
        if end == -1:
            return False
        name = host[1:end]
        rest = host[end + 1:]
        if name != "::1":
            return False
        if rest == "":
            return True
        if not rest.startswith(":"):
            return False
        port = rest[1:]
    else:
        if host.count(":") > 1:
            return False
        if ":" in host:
            name, port = host.split(":", 1)
        else:
            name, port = host, None
        if name not in ("127.0.0.1", "localhost"):
            return False
        if port is None:
            return True
    return bool(port) and port.isdigit() and 0 <= int(port) <= 65535


def _origin_allowed(value, port):
    if value is None:
        return True
    origin = value.strip().lower()
    if not origin:
        return False
    return origin in {
        "http://127.0.0.1:%d" % port,
        "http://localhost:%d" % port,
        "http://[::1]:%d" % port,
    }


def _is_json_content_type(value):
    if not value:
        return False
    return value.split(";", 1)[0].strip().lower() == "application/json"


class Handler(BaseHTTPRequestHandler):
    server_version = "curldiff"

    def log_message(self, format, *args):
        return

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, payload):
        body = (json.dumps(payload, ensure_ascii=True) + "\n").encode("utf-8")
        self._send(status, "application/json; charset=utf-8", body)

    def do_GET(self):
        if not _host_header_allowed(self.headers.get("Host")):
            self._send_json(403, {"status": 2, "error": "forbidden host"})
            return
        if urlparse(self.path).path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE_HTML.encode("utf-8"))
        else:
            self._send_json(404, {"status": 2, "error": "not found"})

    def do_POST(self):
        if not _host_header_allowed(self.headers.get("Host")):
            self._send_json(403, {"status": 2, "error": "forbidden host"})
            return
        if urlparse(self.path).path != "/api/replay":
            self._send_json(404, {"status": 2, "error": "not found"})
            return
        if not _origin_allowed(self.headers.get("Origin"), self.server.server_address[1]):
            self._send_json(403, {"status": 2, "error": "forbidden origin"})
            return
        if not _is_json_content_type(self.headers.get("Content-Type")):
            self._send_json(415, {"status": 2, "error": "Content-Type must be application/json"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(400, {"status": 2, "error": "invalid Content-Length"})
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            self._send_json(400, {"status": 2, "error": "invalid JSON body: %s" % exc})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"status": 2, "error": "request body must be a JSON object"})
            return

        curl = payload.get("curl")
        if not isinstance(curl, str) or not curl.strip():
            self._send_json(400, {"status": 2, "error": "'curl' must be a non-empty string"})
            return

        ignore = payload.get("ignore", "")
        if ignore is None:
            ignore = ""
        if isinstance(ignore, list):
            ignore = ",".join(str(item) for item in ignore)
        elif not isinstance(ignore, str):
            self._send_json(400, {"status": 2, "error": "'ignore' must be a string or list of strings"})
            return

        save = payload.get("save", False)
        if not isinstance(save, bool):
            self._send_json(400, {"status": 2, "error": "'save' must be a boolean"})
            return

        try:
            result = replay_request(curl, ignore=ignore, save=save)
        except CurldiffError as exc:
            result = {"status": 2, "error": str(exc)}
        self._send_json(200, result)


def _check_loopback(host):
    if host == "localhost":
        return
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise CurldiffError("host must be a loopback address (got %r)" % host) from exc
    if not address.is_loopback:
        raise CurldiffError("refusing to bind non-loopback host %r" % host)


def serve(host="127.0.0.1", port=8765):
    """Run the local UI server until interrupted."""
    _check_loopback(host)
    if not isinstance(port, int) or not 0 <= port <= 65535:
        raise CurldiffError("port must be between 0 and 65535")

    server_class = _Server6 if ":" in host else _Server
    try:
        server = server_class((host, port), Handler)
    except OSError as exc:
        raise CurldiffError("cannot bind %s:%s: %s" % (host, port, exc)) from exc

    actual_port = server.server_address[1]
    display_host = "[%s]" % host if ":" in host else host
    print("curldiff serve listening on http://%s:%d" % (display_host, actual_port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
