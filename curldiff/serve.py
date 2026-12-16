"""Minimal local web UI and JSON API for curldiff."""

import ipaddress
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .errors import CurldiffError
from .jsonutil import dumps_strict, loads_strict
from .replay import replay_request

MAX_BODY_BYTES = 1024 * 1024

PAGE_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>curldiff</title>
<style>
  :root {
    color-scheme: light;
    --ink: #111827;
    --muted: #6b7280;
    --line: #d1d5db;
    --bg: #f8fafc;
    --card: #ffffff;
    --ok-bg: #dcfce7;
    --ok-ink: #166534;
    --warn-bg: #fef9c3;
    --warn-ink: #854d0e;
    --err-bg: #fee2e2;
    --err-ink: #991b1b;
    --accent: #111827;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.5 ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; color: var(--ink); background: var(--bg); }
  main { max-width: 1100px; margin: 0 auto; padding: 32px 20px 48px; }
  header { margin-bottom: 20px; }
  h1 { margin: 0; font-size: 28px; letter-spacing: -0.02em; }
  .tagline { margin: 4px 0 0; color: var(--muted); }
  .card { border: 1px solid var(--line); border-radius: 12px; background: var(--card); padding: 16px; }
  label { display: block; margin-bottom: 6px; font-weight: 600; }
  textarea { width: 100%; min-height: 120px; padding: 12px; font: 13px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; border: 1px solid var(--line); border-radius: 8px; background: var(--card); color: var(--ink); resize: vertical; }
  textarea:disabled { background: #f3f4f6; }
  .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; margin-top: 12px; }
  #ignore { flex: 1 1 220px; min-width: 0; padding: 9px 10px; border: 1px solid var(--line); border-radius: 8px; font: inherit; background: var(--card); color: var(--ink); }
  .check { display: flex; align-items: center; gap: 6px; margin: 0; font-weight: 400; white-space: nowrap; }
  button { display: inline-flex; align-items: center; gap: 8px; padding: 9px 20px; border: 0; border-radius: 8px; background: var(--accent); color: #fff; font: 600 15px/1.2 inherit; cursor: pointer; }
  button:hover:not(:disabled) { background: #1f2937; }
  button:disabled { opacity: 0.65; cursor: progress; }
  .kbd-hint { color: var(--muted); font-size: 13px; }
  .banner { display: flex; align-items: flex-start; gap: 10px; margin: 16px 0 12px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--card); }
  .banner .icon { flex: 0 0 auto; font-weight: 700; line-height: 1.5; }
  .banner .banner-body { min-width: 0; }
  .banner .hint { margin-top: 4px; color: var(--muted); font: 12px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; overflow-wrap: anywhere; }
  .banner.idle { color: var(--muted); }
  .banner.loading { border-color: #bfdbfe; background: #eff6ff; color: #1e40af; }
  .banner.success { border-color: #86efac; background: var(--ok-bg); color: var(--ok-ink); }
  .banner.warn { border-color: #fde047; background: var(--warn-bg); color: var(--warn-ink); }
  .banner.error { border-color: #fca5a5; background: var(--err-bg); color: var(--err-ink); }
  .summary { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 12px; }
  .summary[hidden] { display: none; }
  .counter { display: inline-flex; align-items: baseline; gap: 6px; padding: 5px 10px; border: 1px solid var(--line); border-radius: 999px; background: var(--card); font-size: 13px; color: var(--muted); }
  .counter strong { color: var(--ink); font-size: 14px; }
  .counter.added strong { color: var(--ok-ink); }
  .counter.removed strong { color: var(--err-ink); }
  .counter.changed strong { color: var(--warn-ink); }
  .counter.type_changed strong { color: #5b21b6; }
  .panel { border: 1px solid var(--line); border-radius: 12px; background: var(--card); overflow: hidden; }
  .columns { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; background: var(--line); }
  .columns h2 { margin: 0; padding: 10px 12px; font-size: 12px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); background: var(--card); }
  .empty-state { padding: 28px 20px; text-align: center; color: var(--muted); }
  .empty-state strong { display: block; margin-bottom: 6px; color: var(--ink); font-size: 16px; }
  .empty-state p { margin: 0 0 10px; }
  .empty-state pre { display: inline-block; max-width: 100%; margin: 0; padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--bg); color: var(--ink); font: 12px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; overflow-x: auto; text-align: left; }
  .empty-state[hidden] { display: none; }
  .diff-row { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; background: var(--line); border-top: 1px solid var(--line); }
  .diff-row:first-child { border-top: 0; }
  .diff-row > div { padding: 10px 12px; min-width: 0; white-space: pre-wrap; overflow-wrap: anywhere; font: 13px/1.5 ui-monospace, SFMono-Regular, Consolas, monospace; background: var(--card); }
  .diff-row .empty { color: #9ca3af; }
  .diff-row.added .new { background: var(--ok-bg); }
  .diff-row.removed .old { background: var(--err-bg); }
  .diff-row.value_changed .old, .diff-row.value_changed .new, .diff-row.changed .old, .diff-row.changed .new { background: var(--warn-bg); }
  .diff-row.type_changed .old, .diff-row.type_changed .new { background: #ede9fe; }
  @media (max-width: 700px) {
    main { padding: 20px 12px 32px; }
    .controls { align-items: stretch; }
    #ignore { flex-basis: 100%; }
    button { width: 100%; justify-content: center; }
    .columns, .diff-row { grid-template-columns: 1fr; }
    .columns h2:nth-child(2) { display: none; }
    .diff-row > div.old:empty { display: none; }
  }
</style>
</head>
<body>
<main>
  <header>
    <h1>curldiff</h1>
    <p class="tagline">No login. No cloud. Zero collection setup.</p>
  </header>
  <section class="card" aria-label="Curl input">
    <label for="curl">Paste a curl command</label>
    <textarea id="curl" spellcheck="false" placeholder="curl -X POST 'http://localhost:3000/api/items' -H 'Content-Type: application/json' -d '{&quot;a&quot;: 1}'"></textarea>
    <div class="controls">
      <input id="ignore" type="text" placeholder="ignore fields (comma-separated)" aria-label="Ignore fields">
      <label class="check"><input id="save" type="checkbox"> Overwrite baseline</label>
      <button id="replay" type="button">Replay</button>
      <span class="kbd-hint">or press Ctrl+Enter</span>
    </div>
  </section>
  <div id="status" class="banner idle" role="status" aria-live="polite" data-state="idle">
    <span class="icon" id="status-icon" aria-hidden="true">•</span>
    <span class="banner-body">
      <span id="status-text">Ready — paste a curl command and press Replay.</span>
      <div id="hint" class="hint" hidden></div>
    </span>
  </div>
  <section id="summary" class="summary" aria-label="Change summary" hidden>
    <span class="counter added"><strong id="count-added">0</strong> added</span>
    <span class="counter removed"><strong id="count-removed">0</strong> removed</span>
    <span class="counter changed"><strong id="count-changed">0</strong> changed</span>
    <span class="counter type_changed"><strong id="count-type_changed">0</strong> type_changed</span>
  </section>
  <section id="panel" class="panel" aria-label="Response diff">
    <div class="columns"><h2>Baseline</h2><h2>Current</h2></div>
    <div id="empty" class="empty-state">
      <strong>Paste a curl command and press Replay</strong>
      <p>The first run saves a baseline; every later run shows exactly which fields changed.</p>
      <pre><code>curl 'http://localhost:3000/api/users/1'</code></pre>
    </div>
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
  var statusIcon = document.getElementById("status-icon");
  var statusText = document.getElementById("status-text");
  var hintEl = document.getElementById("hint");
  var panelEl = document.getElementById("panel");
  var emptyEl = document.getElementById("empty");
  var diffEl = document.getElementById("diff");
  var summaryEl = document.getElementById("summary");
  var countAdded = document.getElementById("count-added");
  var countRemoved = document.getElementById("count-removed");
  var countChanged = document.getElementById("count-changed");
  var countTypeChanged = document.getElementById("count-type_changed");
  var busy = false;

  function setStatus(state, icon, text, hint) {
    statusEl.className = "banner " + state;
    statusEl.setAttribute("data-state", state);
    statusIcon.textContent = icon;
    statusText.textContent = text;
    if (hint) {
      hintEl.textContent = hint;
      hintEl.hidden = false;
    } else {
      hintEl.textContent = "";
      hintEl.hidden = true;
    }
  }

  function setBusy(loading) {
    busy = loading;
    replayButton.disabled = loading;
    replayButton.textContent = loading ? "Replaying…" : "Replay";
    curlInput.disabled = loading;
    ignoreInput.disabled = loading;
    saveInput.disabled = loading;
    panelEl.setAttribute("aria-busy", loading ? "true" : "false");
  }

  function resetSummary() {
    countAdded.textContent = "0";
    countRemoved.textContent = "0";
    countChanged.textContent = "0";
    countTypeChanged.textContent = "0";
    summaryEl.hidden = true;
  }

  function pretty(value) {
    if (typeof value === "string") return value;
    var text = JSON.stringify(value, null, 2);
    return text === undefined ? String(value) : text;
  }

  function makeCell(className, text) {
    var cell = document.createElement("div");
    cell.className = className;
    if (text === null || text === undefined) {
      cell.textContent = "—";
      cell.classList.add("empty");
    } else {
      cell.textContent = text;
    }
    return cell;
  }

  function renderDiff(entries) {
    diffEl.replaceChildren();
    var counts = { added: 0, removed: 0, value_changed: 0, type_changed: 0 };
    entries.forEach(function (entry) {
      if (Object.prototype.hasOwnProperty.call(counts, entry.type)) {
        counts[entry.type] += 1;
      }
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
        kind = "type_changed";
        oldText = "type_changed " + path + "\\n" + entry.from_type;
        newText = "type_changed " + path + "\\n" + entry.to_type;
      } else {
        kind = "value_changed";
        oldText = "value_changed " + path + "\\n" + pretty(entry.from);
        newText = "value_changed " + path + "\\n" + pretty(entry.to);
      }
      row.className = "diff-row " + kind;
      row.setAttribute("data-kind", kind);
      row.setAttribute("data-path", path);
      row.appendChild(makeCell("old", oldText));
      row.appendChild(makeCell("new", newText));
      diffEl.appendChild(row);
    });
    countAdded.textContent = String(counts.added);
    countRemoved.textContent = String(counts.removed);
    countChanged.textContent = String(counts.value_changed);
    countTypeChanged.textContent = String(counts.type_changed);
    summaryEl.hidden = false;
  }

  async function replay() {
    if (busy) return;
    var curl = curlInput.value.trim();
    if (!curl) {
      emptyEl.hidden = true;
      diffEl.replaceChildren();
      resetSummary();
      setStatus("error", "✖", "Paste a curl command first.", "Example: curl 'http://localhost:3000/api/users/1'");
      curlInput.focus();
      return;
    }
    emptyEl.hidden = true;
    resetSummary();
    setBusy(true);
    setStatus("loading", "…", "Running request…", "");
    try {
      var response = await fetch("/api/replay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ curl: curl, ignore: ignoreInput.value, save: saveInput.checked })
      });
      var data = await response.json();
      if (data.error || data.status === 2) {
        diffEl.replaceChildren();
        resetSummary();
        setStatus("error", "✖", data.error || "Request failed", data.hint || "");
      } else if (data.baseline_saved) {
        diffEl.replaceChildren();
        resetSummary();
        setStatus("success", "✔", "Baseline saved — run the same command again to see changes.", "");
      } else if (!data.diff || !data.diff.length) {
        diffEl.replaceChildren();
        renderDiff([]);
        setStatus("success", "✔", "No differences", "");
      } else {
        renderDiff(data.diff);
        setStatus("warn", "⚠", data.diff.length + (data.diff.length === 1 ? " difference" : " differences"), "");
      }
    } catch (err) {
      diffEl.replaceChildren();
      resetSummary();
      setStatus("error", "✖", "Request failed: " + err, "Check that curldiff serve is still running, then try again.");
    } finally {
      setBusy(false);
    }
  }

  replayButton.addEventListener("click", replay);
  document.addEventListener("keydown", function (event) {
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


def _display_host(host):
    if ":" in host and not host.startswith("["):
        return "[%s]" % host
    return host


def _bound_host(server):
    host = server.server_address[0]
    if host in ("0.0.0.0", ""):
        return "127.0.0.1"
    if host == "::":
        return "::1"
    return host


def _base_url(server):
    return "http://%s:%d" % (_display_host(_bound_host(server)), server.server_address[1])


def _serve_command(host="127.0.0.1", port=8765):
    # --host takes a bare host, unlike URLs which bracket IPv6 literals.
    return "curldiff serve --host %s --port %d" % (host, port)


def _serve_hint(server):
    return _serve_command(_bound_host(server), server.server_address[1])


def _api_hint(server):
    return (
        "curl -X POST %s/api/replay -H 'Content-Type: application/json' "
        "-d '{\"curl\": \"curl http://localhost:3000/api/users/1\"}'" % _base_url(server)
    )


def _origin_hint(server):
    return "Open %s/ directly instead of calling the API cross-origin" % _base_url(server)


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
        try:
            text = dumps_strict(payload, ensure_ascii=True, hint=_api_hint(self.server))
        except CurldiffError:
            status = 500
            text = dumps_strict(
                {
                    "status": 2,
                    "error": "cannot serialize JSON response",
                    "hint": _api_hint(self.server),
                },
                ensure_ascii=True,
                hint=_api_hint(self.server),
            )
        body = (text + "\n").encode("utf-8")
        self._send(status, "application/json; charset=utf-8", body)

    def _reject(self, status, error, hint, drain=False):
        if drain:
            self._discard_body()
        self._send_json(status, {"status": 2, "error": error, "hint": hint})

    def _discard_body(self):
        """Consume a declared request body so closing cannot reset the peer."""
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return
        if 0 < length <= MAX_BODY_BYTES:
            try:
                self.rfile.read(length)
            except OSError:
                pass

    def do_GET(self):
        if not _host_header_allowed(self.headers.get("Host")):
            self._reject(
                403,
                "forbidden host: curldiff serve only accepts loopback Host headers",
                _serve_hint(self.server),
            )
            return
        if urlparse(self.path).path == "/":
            self._send(200, "text/html; charset=utf-8", PAGE_HTML.encode("utf-8"))
        else:
            self._reject(404, "not found", "Open %s/ in a browser" % _base_url(self.server))

    def do_POST(self):
        if not _host_header_allowed(self.headers.get("Host")):
            self._reject(
                403,
                "forbidden host: curldiff serve only accepts loopback Host headers",
                _serve_hint(self.server),
                drain=True,
            )
            return
        if urlparse(self.path).path != "/api/replay":
            self._reject(404, "not found", _api_hint(self.server))
            return
        if not _origin_allowed(self.headers.get("Origin"), self.server.server_address[1]):
            self._reject(
                403,
                "forbidden origin: cross-origin requests are rejected to protect local baselines",
                _origin_hint(self.server),
                drain=True,
            )
            return
        if not _is_json_content_type(self.headers.get("Content-Type")):
            self._reject(
                415,
                "Content-Type must be application/json",
                _api_hint(self.server),
                drain=True,
            )
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self._reject(
                400,
                "invalid Content-Length (max %d bytes)" % MAX_BODY_BYTES,
                _api_hint(self.server),
            )
            return

        raw = self.rfile.read(length)
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            self._reject(400, "invalid JSON body: %s" % exc, _api_hint(self.server))
            return
        try:
            payload = loads_strict(
                text,
                "request body",
                _api_hint(self.server),
                invalid_template="invalid JSON body: {error}",
            )
        except CurldiffError as exc:
            self._reject(400, str(exc), _api_hint(self.server))
            return
        if not isinstance(payload, dict):
            self._reject(
                400,
                "request body must be a JSON object",
                _api_hint(self.server),
            )
            return

        curl = payload.get("curl")
        if not isinstance(curl, str) or not curl.strip():
            self._reject(
                400,
                "'curl' must be a non-empty string",
                "{\"curl\": \"curl 'http://localhost:3000/api/users/1'\"}",
            )
            return

        ignore = payload.get("ignore", "")
        if ignore is None:
            ignore = ""
        if isinstance(ignore, list):
            ignore = ",".join(str(item) for item in ignore)
        elif not isinstance(ignore, str):
            self._reject(400, "'ignore' must be a string or list of strings", _api_hint(self.server))
            return

        save = payload.get("save", False)
        if not isinstance(save, bool):
            self._reject(400, "'save' must be a boolean", _api_hint(self.server))
            return

        try:
            result = replay_request(curl, ignore=ignore, save=save)
        except CurldiffError as exc:
            result = {
                "status": 2,
                "error": str(exc),
                "hint": getattr(exc, "hint", None) or _api_hint(self.server),
            }
        self._send_json(200, result)


def _check_loopback(host):
    if host == "localhost":
        return
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise CurldiffError(
            "host must be a loopback address (got %r)" % host,
            _serve_command(),
        ) from exc
    if not address.is_loopback:
        raise CurldiffError(
            "refusing to bind non-loopback host %r: the UI can replay arbitrary curls and "
            "write baselines, so it only listens on loopback" % host,
            _serve_command(),
        )


def serve(host="127.0.0.1", port=8765):
    """Run the local UI server until interrupted."""
    _check_loopback(host)
    if not isinstance(port, int) or not 0 <= port <= 65535:
        raise CurldiffError(
            "port must be between 0 and 65535",
            _serve_command(),
        )

    server_class = _Server6 if ":" in host else _Server
    try:
        server = server_class((host, port), Handler)
    except OSError as exc:
        raise CurldiffError(
            "cannot bind %s:%s: %s" % (host, port, exc),
            _serve_command("127.0.0.1", port if isinstance(port, int) and port > 0 else 8765),
        ) from exc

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
