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
# baseline saved

# 2. Change backend code, restart, run the same command again
curldiff replay -c "curl 'http://localhost:3000/api/users/1'"
# value_changed user.name: "Ada" -> "Grace"     (exit 1)

# 3. Accept the new response as the baseline (resets it)
curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --save
# baseline saved
```

## Real terminal output

`curldiff diff before.json after.json --color` (four entry types, semantic ANSI colors: green = added, red = removed, yellow = changed / type_changed):

```ansi
[33mtype_changed active: boolean -> string[0m
[32madded email: "grace@example.com"[0m
[31mremoved roles: ["admin"][0m
[33mvalue_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"[0m
[33mvalue_changed user.name: "Ada" -> "Grace"[0m
```

- Colors turn on automatically when stdout is a TTY (and the Windows console supports VT / can be switched to it).
- `--color` forces ANSI colors and overrides a non-empty `NO_COLOR` (handy for demos/CI logs); `--no-color` or a non-empty `NO_COLOR` disables them. `--color` and `--no-color` are mutually exclusive.
- Piped output is plain by default; `--color` is the only way to force ANSI into a pipe. JSON output is never colored.
- Control and non-printable characters in paths are escaped (`\x1b`, `\n`, …) in text output, so JSON keys cannot inject terminal escapes; `--json` output remains valid JSON.
- Entries are sorted by `path`, so output is deterministic.

## For AI Agents

`curldiff` is designed as a regression loop you can run without a browser or account: edit backend code, replay the same `curl`, branch on the exit code.

### Exit-code contract

| Exit code | Meaning | stdout | stderr |
| --- | --- | --- | --- |
| `0` | Baseline saved, or no differences | `baseline saved` / `no differences` / JSON | — |
| `1` | Structural differences found | text diff or JSON | — |
| `2` | Usage, curl parse, network/timeout, non-JSON, or file error | — | runtime error: one line `curldiff: <message>`; usage error: argparse `usage:` block plus `curldiff: <command>: error: ...` |

### `--json` output shapes

`parse`, `replay`, and `diff` accept `--json` (`replay`/`diff` also accept `--format json`). `serve` is a UI/server command and does not take `--json`.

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

### `curldiff parse -c '<curl>' [--json] [--color | --no-color]`

Parses `curl` into `{method, url, headers, body}` as JSON (always JSON; `--json` is accepted for symmetry).

Supported options: `-X/--request`, repeatable `-H/--header "Name: value"`, `-d/--data/--data-raw/--data-binary`, `-G/--get`, `--compressed`, `-u/--user user:pass` (becomes `Authorization: Basic ...`), `-A/--user-agent`, `-e/--referer`, `-b/--cookie` (becomes a `Cookie` header, repeated values joined with `; `), `--url`, and a bare URL. Header names and methods must be valid HTTP tokens, and header values cannot contain control characters (exit `2` otherwise). `-L/--location`, `-k/--insecure`, `-s/--silent`, `-m/--max-time`, `--connect-timeout`, and other common curl flags are accepted without crashing; unknown options that take a value are skipped rather than breaking parsing.

Unknown-option heuristic limit: an unknown flag followed by a non-URL token is assumed to take that token as its value; a URL-shaped token is never swallowed by an unknown flag. Because curldiff replays a single request, a second positional URL (for example `curl http://host/ok --unknown https://example.test/value`) is rejected as ambiguous with exit `2` instead of silently replacing the first target. Use `--url` to select the target explicitly when the pasted command contains more than one URL.

The method defaults to `GET`, or `POST` when data is present without `-X`. Repeated data options are joined with `&` in order, as curl does. With `-G/--get`, data moves into the URL query string (also joined with `&`, appending to any existing query), the body is empty, and the method is `GET` unless `-X` overrides it. `body` is `""` when no data was supplied. Redirects are followed by default (standard `urllib` behavior).

### `curldiff replay -c '<curl>' [--label L] [--ignore f1,f2] [--save] [--timeout S] [--format text|json] [--json] [--color | --no-color]`

Executes the request and stores baselines in `.curldiff/baselines/<label>.json` (relative to the current directory). The default label is a slug of `METHOD url`; explicit labels may contain letters, digits, `.`, `_`, and `-`.

- No baseline yet: saves the response and prints `baseline saved` (exit `0`).
- Baseline exists: prints the structural diff (exit `0` if identical, `1` if different).
- `--save`: overwrites the baseline with the current response (exit `0`).
- `--timeout S`: request timeout in seconds (default `30`); must be finite, positive, and within the platform's socket limit.
- `--format json` / `--json`: prints `{"status": 0|1, "diff": [...]}` (or `{"status": 0, "baseline_saved": true, "label": ..., "path": ...}`).
- Text output is colored on a TTY; `--color` forces colors, `--no-color` or `NO_COLOR=1` disables them.
- Runtime errors (curl parse, network, timeout, non-JSON response, invalid values) print one line `curldiff: ...` to stderr and exit `2`. Argparse usage errors print its `usage:` block plus `curldiff: error: ...` and also exit `2`.
- Response bodies are capped at 10 MiB raw and 10 MiB decompressed; larger responses exit `2`.

Baseline files contain the parsed response under `body` and request metadata (`label`, `method`, `url`, `saved_at`, `http_status`, `content_type`) under `meta`.

### `curldiff diff A.json B.json [--ignore ...] [--format text|json] [--json] [--color | --no-color]`

Structurally diffs two parsed JSON files. Exit `0` when equal after ignores, `1` when different, `2` on read/parse error. `--format json` / `--json` prints the diff entry array. Text output follows the same color rules as `replay`.

### `curldiff serve [--host 127.0.0.1] [--port 8765]`

Starts a loopback-only single-page UI: paste a curl command, optionally set ignore fields and **Overwrite baseline**, click **Replay**, and inspect a side-by-side panel (green = added, red = removed, yellow = changed). Non-loopback hosts are refused. Requests to `/api/replay` must use `Content-Type: application/json` (otherwise `415`), must have no `Origin` or a same-origin loopback `Origin` (otherwise `403`), and must carry a loopback `Host` header (otherwise `403`).

- `GET /` returns the HTML page.
- `POST /api/replay` accepts JSON `{"curl": "...", "ignore": "...", "save": false}` and returns JSON with a numeric `status` (the exit code) plus either `diff`, `baseline_saved`, or `error`:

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
