# curldiff

**No login. No cloud. Zero collection setup.** Replay a `curl` command and see exactly which JSON fields changed.

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Zero runtime dependencies](https://img.shields.io/badge/dependencies-zero-2ea44f)](#commands)
[![Tests: unittest](https://img.shields.io/badge/tests-unittest-2ea44f)](#development)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

`curldiff` parses a `curl` command, replays it against your local backend, and structurally diffs the JSON response against a saved baseline. Python 3.9+, standard library only at runtime.

## Why curldiff?

| | Postman | Bruno | curl + jq | **curldiff** |
| --- | --- | --- | --- | --- |
| Setup | Install app, sign in | Install app | Already have `curl` | `pip install .` (Python 3.9+, stdlib) |
| Login / cloud | Account, cloud sync | Local-first desktop app | None | **None** |
| Collection project | Yes, collections/workspaces | Yes, `.bru` collection files | No | **No** — paste the `curl` you already have |
| Replay + structural diff | Via scripts/tests | Via scripts/tests | Hand-written `jq` / `diff` | **Built in** — typed JSON diff vs saved baseline |
| CI exit codes | Via Newman | Via CLI scripts | You write them | **`0` same / `1` diff / `2` error** |
| Runtime footprint | Electron app | Desktop app | Shell + jq | Single Python package, zero runtime deps |

## How it works

```mermaid
graph LR
    A["Paste curl command"] --> B["curldiff parse<br/>curl → method, url, headers, body"]
    B --> C["curldiff replay<br/>send HTTP request"]
    C --> D{"Baseline exists?"}
    D -- "no / --save" --> E["Save .curldiff/baselines/label.json"]
    E --> F["exit 0 — baseline saved"]
    D -- "yes" --> G["Structural JSON diff<br/>added / removed / type_changed / value_changed"]
    G --> H{"Any differences?"}
    H -- "no" --> I["exit 0 — no differences"]
    H -- "yes" --> J["Colorized diff on stdout<br/>exit 1"]
    G -. "parse / network / non-JSON error" .-> K["curldiff: message on stderr<br/>exit 2"]
```

## 3-step quickstart

```sh
# 0. Install from a checkout (Python 3.9+; stdlib only)
python -m venv .venv
. .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install .
# No install? `python -m curldiff ...` works from the repo root.

# 1. First replay saves a baseline and exits 0
curldiff replay -c "curl 'http://localhost:3000/api/users/1'"
# ✔ baseline saved  GET http://localhost:3000/api/users/1  (52 ms, 5 fields)

# 2. Change backend code, restart, run the same command again
curldiff replay -c "curl 'http://localhost:3000/api/users/1'"
# ⚠ 3 differences  (43 ms, 5 fields compared · 1 ignored)
#   ! type_changed active: boolean -> string
#   ✚ added email: "ada@example.com"
#   ~ value_changed name: "Ada" -> "Ada Lovelace"
#   summary: 1 added · 0 removed · 1 value_changed · 1 type_changed · 1 ignored · 43 ms   (exit 1)

# 3. Accept the new response as the baseline (resets it)
curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --save
# ✔ baseline saved  GET http://localhost:3000/api/users/1  (40 ms, 6 fields)
```

## Real terminal output

Human-readable text mode leads with one status line, indents one row per change, and — when there are differences — ends with a summary panel (`no differences` stays a single line). Captured from real runs:

```text
$ curldiff replay -c "curl 'http://127.0.0.1:52041/api/users/1'" --label users
✔ baseline saved  GET http://127.0.0.1:52041/api/users/1  (52 ms, 5 fields)
[exit 0]

$ curldiff replay -c "curl 'http://127.0.0.1:52041/api/users/1'" --label users --ignore updated_at
✔ no differences  (38 ms, 4 fields compared · 1 ignored)
[exit 0]

$ curldiff replay -c "curl 'http://127.0.0.1:52041/api/users/1'" --label users --ignore updated_at
⚠ 3 differences  (43 ms, 5 fields compared · 1 ignored)
  ! type_changed active: boolean -> string
  ✚ added email: "ada@example.com"
  ~ value_changed name: "Ada" -> "Ada Lovelace"
  summary: 1 added · 0 removed · 1 value_changed · 1 type_changed · 1 ignored · 43 ms
[exit 1]

$ curldiff parse -c "curl -X POST 'http://localhost:3000/api/items' -H 'Content-Type: application/json' -H 'X-Token: abc' -d '{\"name\": \"widget\"}'" --format text
✔ parsed POST http://localhost:3000/api/items  (2 headers, 18-byte body, 0 ms)
[exit 0]
```

- **Icons:** `✔` ok / `⚠` diff or warning / `✖` error, with row icons `✚` added, `✖` removed, `~` value_changed, `!` type_changed.
- **ASCII fallback:** when stdout's encoding cannot represent the icons (for example `PYTHONIOENCODING=cp1252` or `ascii`), curldiff automatically switches to `[OK]`, `[!]`, `[x]`, `+`, `-`, `~`, `!` and `|` separators — never mojibake:

```text
$ PYTHONUTF8=0 PYTHONIOENCODING=cp1252 curldiff diff a.json b.json
[!] 2 differences  (0 ms, 2 fields compared)
  ~ value_changed café: "old" -> "new"
  ~ value_changed value: 1 -> 2
  summary: 0 added | 0 removed | 2 value_changed | 0 type_changed | 0 ignored | 0 ms

$ PYTHONUTF8=0 PYTHONIOENCODING=ascii curldiff diff a.json b.json
[!] 2 differences  (0 ms, 2 fields compared)
  ~ value_changed caf\xe9: "old" -> "new"
  ~ value_changed value: 1 -> 2
  summary: 0 added | 0 removed | 2 value_changed | 0 type_changed | 0 ignored | 0 ms
```

- **Colors:** green = added, red = removed, yellow = value_changed / type_changed. Colors turn on automatically when stdout is a TTY (and the Windows console supports VT / can be switched to it). `--color` forces ANSI colors and overrides a non-empty `NO_COLOR` (handy for demos/CI logs); `--no-color` or a non-empty `NO_COLOR` disables them. `--color` and `--no-color` are mutually exclusive.
- **Counters:** `fields compared` counts distinct leaf paths in scope across both after-ignore trees (a path present on both sides, including a value change, counts once; paths are identified by their key/index segments, so a literal `"a.b"` key and a nested `a.b` field are distinct); `ignored` counts unique field paths removed by `--ignore` across both sides using the same segment identity. Baseline-save lines show the leaf count of the saved response.
- **Pipes and JSON:** piped output is plain by default; `--color` is the only way to force ANSI into a pipe. `--json` / `--format json` output is always pure JSON — no icons, colors, or summary panel — and stays machine-parsable. Non-finite numbers (`NaN`, `Infinity`, or overflowing literals such as `1e400`) are rejected on input and output with `curldiff: unsupported non-finite number ...` (exit `2`) instead of emitting invalid JSON.
- **Safe text:** control and non-printable characters in paths are escaped (`\x1b`, `\n`, …) in text output, so JSON keys cannot inject terminal escapes; `--json` output remains valid JSON with original paths. Entries are sorted by `path`, so output is deterministic.
- **Friendly errors:** runtime failures print `✖ curldiff: <what went wrong>` plus a runnable `Try: <next command>` on stderr and exit `2` (the marker falls back to `[x]` when the terminal encoding cannot represent `✖`). Argparse errors print `✖ curldiff: error: <message>`, `Try: <concrete example>`, and `Run 'curldiff --help' for all options.`; no arguments prints the intro plus examples and `Try: curldiff --help`. Tracebacks are never shown.

## For AI Agents

`curldiff` is designed as a regression loop you can run without a browser or account: edit backend code, replay the same `curl`, branch on the exit code.

### Exit-code contract

| Exit code | Meaning | stdout | stderr |
| --- | --- | --- | --- |
| `0` | Baseline saved, or no differences | `baseline saved` / `no differences` / JSON | — |
| `1` | Structural differences found | text diff or JSON | — |
| `2` | Usage, curl parse, network/timeout, non-JSON, non-finite number, or file error | — | `✖ curldiff: <message>` plus `Try: <runnable example>` (argparse errors print `✖ curldiff: error: <message>`, `Try: ...`, and `Run 'curldiff --help'`; `--help` itself prints the standard argparse `usage:` block; the marker is `[x]` when stdout/stderr cannot encode `✖`) |

### `--json` output shapes

`parse`, `replay`, and `diff` accept `--json` (`parse`/`replay`/`diff` also accept `--format json`; `parse` defaults to JSON and switches to the one-line summary with `--format text`). `serve` is a UI/server command and does not take `--json`. JSON output is never decorated with icons, ANSI colors, or a summary panel.

`curldiff replay -c '<curl>' --label demo --json` — baseline saved on first run:

```json
{
  "status": 0,
  "baseline_saved": true,
  "label": "demo",
  "path": ".curldiff/baselines/demo.json"
}
```

(The `path` uses the OS-native separator; on Windows it is `.curldiff\baselines\demo.json`.)

`curldiff replay -c '<curl>' --label demo --json` — baseline exists:

```json
{
  "status": 1,
  "diff": [
    {"type": "type_changed", "path": "active", "from_type": "boolean", "to_type": "string"},
    {"type": "added", "path": "email", "value": "grace@example.com"},
    {"type": "removed", "path": "roles", "value": ["admin"]},
    {"type": "value_changed", "path": "user.name", "from": "Ada", "to": "Grace"}
  ]
}
```

`status` equals the process exit code (`0` or `1`). `diff` is `[]` when there are no differences.

`curldiff diff before.json after.json --json` — a bare JSON **array** of diff entries (exit `1` when non-empty, `0` with `[]` when equal):

| `type` | Fields | Meaning |
| --- | --- | --- |
| `added` | `path`, `value` | Key exists only in the current response |
| `removed` | `path`, `value` | Key exists only in the baseline |
| `type_changed` | `path`, `from_type`, `to_type` | Same key, different JSON type |
| `value_changed` | `path`, `from`, `to` | Same type, different value |

JSON type names: `null`, `boolean`, `number`, `string`, `array`, `object`. Paths look like `data.items[0].id` (root is `""`). Arrays compare index by index.

`curldiff parse -c '<curl>' --json` — parsed request:

```json
{"method": "GET", "url": "http://localhost:3000/api/users/1", "headers": {}, "body": ""}
```

### Copy-paste regression loop

```sh
CURL="curl 'http://localhost:3000/api/users/1'"

out=$(curldiff replay -c "$CURL" --ignore timestamp --json 2>curldiff.err)
code=$?

if [ "$code" -eq 0 ]; then
  echo "OK: baseline saved or response unchanged"
elif [ "$code" -eq 1 ]; then
  echo "API response changed:"
  printf '%s\n' "$out"
  # optionally: printf '%s' "$out" | python -c 'import json,sys; print([e["path"] for e in json.load(sys.stdin)["diff"]])'
else
  echo "curldiff error: $(cat curldiff.err)" >&2
fi
exit "$code"
```

Use `--ignore timestamp,request_id` to drop dynamic fields before diffing; use `--save` to accept the current response as the new baseline. To inspect `diff` output for two files instead, run `curldiff diff baseline.json current.json --json`.

## Commands

### `curldiff parse -c '<curl>' [--format text|json] [--json] [--color | --no-color]`

Parses `curl` into `{method, url, headers, body}`. Default output (and `--json` / `--format json`) is JSON; `--format text` prints a concise one-line summary such as `✔ parsed POST http://localhost:3000/api/items  (2 headers, 18-byte body, 0 ms)`.

Supported options: `-X/--request`, repeatable `-H/--header "Name: value"`, `-d/--data/--data-raw/--data-binary`, `-G/--get`, `--compressed`, `-u/--user user:pass` (becomes `Authorization: Basic ...`), `-A/--user-agent`, `-e/--referer`, `-b/--cookie` (becomes a `Cookie` header, repeated values joined with `; `), `--url`, and a bare URL. Header names and methods must be valid HTTP tokens, and header values cannot contain control characters (exit `2` otherwise). `-L/--location`, `-k/--insecure`, `-s/--silent`, `-m/--max-time`, `--connect-timeout`, and other common curl flags are accepted without crashing; unknown options that take a value are skipped rather than breaking parsing.

Unknown-option heuristic limit: an unknown flag followed by a non-URL token is assumed to take that token as its value; a URL-shaped token is never swallowed by an unknown flag. Because curldiff replays a single request, a second positional URL (for example `curl http://host/ok --unknown https://example.test/value`) is rejected as ambiguous with exit `2` instead of silently replacing the first target. Use `--url` to select the target explicitly when the pasted command contains more than one URL.

The method defaults to `GET`, or `POST` when data is present without `-X`. Repeated data options are joined with `&` in order, as curl does. With `-G/--get`, data moves into the URL query string (also joined with `&`, appending to any existing query), the body is empty, and the method is `GET` unless `-X` overrides it. `body` is `""` when no data was supplied. Redirects are followed by default (standard `urllib` behavior).

### `curldiff replay -c '<curl>' [--label L] [--ignore f1,f2] [--save] [--timeout S] [--format text|json] [--json] [--color | --no-color]`

Executes the request and stores baselines in `.curldiff/baselines/<label>.json` (relative to the current directory). The default label is a slug of `METHOD url`; explicit labels may contain letters, digits, `.`, `_`, and `-`.

- No baseline yet: saves the response and prints `✔ baseline saved  METHOD URL  (12 ms, 4 fields)` where `4 fields` is the leaf count of the saved response (exit `0`).
- Baseline exists: prints a status header (`⚠ N differences  (18 ms, 5 fields compared · 1 ignored)` or `✔ no differences  (...)`) followed by indented, icon-prefixed rows and a `summary:` line with per-type counts, ignored-field count, and elapsed ms (exit `0` if identical, `1` if different).
- `--save`: overwrites the baseline with the current response (exit `0`).
- `--timeout S`: request timeout in seconds (default `30`); must be finite, positive, and within the platform's socket limit.
- `--format json` / `--json`: prints `{"status": 0|1, "diff": [...]}` (or `{"status": 0, "baseline_saved": true, "label": ..., "path": ...}`) with no icons, ANSI codes, or summary panel.
- Text output uses Unicode icons and is colored on a TTY; icons automatically fall back to ASCII when stdout cannot encode them, `--color` forces colors, and `--no-color` or `NO_COLOR=1` disables them.
- Runtime errors (curl parse, network, timeout, non-JSON response, non-finite number, invalid values) print `✖ curldiff: <message>` plus a runnable `Try: <next command>` on stderr and exit `2`. Argparse errors print `✖ curldiff: error: <message>`, `Try: <concrete example>`, and `Run 'curldiff --help' for all options.` (no bare `usage:` dump), and also exit `2`. Tracebacks are never shown.
- Response bodies are capped at 10 MiB raw and 10 MiB decompressed; larger responses exit `2`.

Baseline files contain the parsed response under `body` and request metadata (`label`, `method`, `url`, `saved_at`, `http_status`, `content_type`) under `meta`.

### `curldiff diff A.json B.json [--ignore ...] [--format text|json] [--json] [--color | --no-color]`

Structurally diffs two parsed JSON files. Exit `0` when equal after ignores, `1` when different, `2` on read/parse error (with a runnable `Try: curldiff diff baseline.json current.json` hint). `--format json` / `--json` prints the bare diff entry array. Text output uses the same status header, icons, summary panel, ASCII fallback, and color rules as `replay`.

### `curldiff serve [--host 127.0.0.1] [--port 8765]`

Starts a loopback-only single-page UI. Before the first replay it shows an empty state ("Paste a curl command and press Replay") with a copyable example; while a request runs the controls are disabled and the status banner shows a loading state; afterward a clear success/warning/error banner reports the outcome, summary counters show added / removed / changed / type_changed totals, and the side-by-side panel highlights each row (green = added, red = removed, yellow = value_changed, violet = type_changed). Press **Ctrl+Enter** (or Cmd+Enter) to replay, and the layout stacks cleanly on narrow screens. Non-loopback hosts are refused with an explanation and the safe invocation `curldiff serve --host 127.0.0.1`. Requests to `/api/replay` must use `Content-Type: application/json` (otherwise `415`), must have no `Origin` or a same-origin loopback `Origin` (otherwise `403`), and must carry a loopback `Host` header (otherwise `403`); rejection bodies stay JSON with `status`, `error`, and a runnable `hint`.

- `GET /` returns the HTML page.
- `POST /api/replay` accepts JSON `{"curl": "...", "ignore": "...", "save": false}` and returns JSON with a numeric `status` (the exit code) plus either `diff`, `baseline_saved`, or `error` (with a `hint`):

```sh
curl -s http://127.0.0.1:8765/api/replay \
  -H 'Content-Type: application/json' \
  -d '{"curl": "curl http://localhost:3000/api/users/1", "ignore": "timestamp"}'
# {"status": 1, "diff": [{"type": "value_changed", "path": "user.name", "from": "Ada", "to": "Grace"}]}
```

## `--ignore`

`--ignore` takes a comma-separated list:

- A bare name matches an object key with that final segment at any depth: `--ignore timestamp,request_id` ignores top-level `timestamp` and `data.request_id`.
- A dotted path (or indexed path) matches that exact path from the root: `--ignore data.meta.ts,items[0].id`.

Ignored fields are removed from both sides before comparison.

## Development

```sh
python -m unittest discover -s tests -v
```

See [`docs/AC-REPORT.md`](docs/AC-REPORT.md) for captured acceptance-test runs and [`docs/DESIGN-REVIEW.md`](docs/DESIGN-REVIEW.md) for the design review.

## License

MIT. See [LICENSE](LICENSE).
