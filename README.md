# curldiff

**Re-run the same `curl`. See exactly which JSON fields changed.**

No login. No cloud. Zero collection setup.

`curldiff` parses a `curl` command, replays it against your local backend, and structurally diffs the JSON response against the saved baseline. Python 3.9+, standard library only at runtime.

## 3-second quickstart

```sh
pipx install curldiff

# 1. First run saves a baseline and exits 0.
curldiff replay -c "curl 'http://localhost:3000/api/users/1'"

# 2. Change backend code, restart, and run the same command again.
curldiff replay -c "curl 'http://localhost:3000/api/users/1'"
# value_changed user.name: "Ada" -> "Grace"     (exit 1)

# 3. Accept the new response as the baseline.
curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --save
```

No install needed: `python -m curldiff ...` works from a checkout.

## Worked example

```sh
# Parse a curl command into {method, url, headers, body}.
$ curldiff parse -c 'curl -X POST "http://localhost:3000/api/users" -H "Content-Type: application/json" -d "{\"name\":\"Ada\"}"'
{
  "method": "POST",
  "url": "http://localhost:3000/api/users",
  "headers": {
    "Content-Type": "application/json"
  },
  "body": "{\"name\":\"Ada\"}"
}

# First replay saves .curldiff/baselines/<slug>.json and exits 0.
$ curldiff replay -c "curl 'http://localhost:3000/api/users/1'"
baseline saved

# Suppose the baseline response was:
#   {"user": {"id": 7, "name": "Ada"}, "timestamp": "2026-01-01T00:00:00Z"}
# and the backend now returns "Grace" with a new timestamp.
$ curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --ignore timestamp
value_changed user.name: "Ada" -> "Grace"
$ echo $?
1

# You can also diff two response files directly.
$ curldiff diff old.json new.json --ignore data.request_id --format json
[
  {
    "type": "value_changed",
    "path": "user.name",
    "from": "Ada",
    "to": "Grace"
  }
]
$ echo $?
1
```

## Commands

### `curldiff parse -c '<curl>' [--json]`

Parses `curl` into `{method, url, headers, body}` as JSON.

Supported options: `-X/--request`, repeatable `-H/--header "Name: value"`, `-d/--data/--data-raw/--data-binary`, `-G/--get`, `--compressed`, `-u/--user user:pass` (becomes `Authorization: Basic ...`), `--url`, and a bare URL. Single and double quotes are handled. Unknown options that take a value have the value skipped rather than crashing.

The method defaults to `GET`, or `POST` when data is present without `-X`. Repeated data options are joined with `&` in order, as curl does. With `-G/--get`, data moves into the URL query string (also joined with `&`, appending to any existing query), the body is empty, and the method is `GET` unless `-X` overrides it. `body` is `""` when no data was supplied.

### `curldiff replay -c '<curl>' [--label L] [--ignore f1,f2] [--save] [--timeout S] [--format text|json]`

Executes the request and stores baselines in `.curldiff/baselines/<label>.json` (relative to the current directory). The default label is a slug of `METHOD url`; explicit labels may contain letters, digits, `.`, `_`, and `-`.

- No baseline yet: saves the response and prints `baseline saved` (exit `0`).
- Baseline exists: prints the structural diff (exit `0` if identical, `1` if different).
- `--save`: overwrites the baseline with the current response (exit `0`).
- `--timeout S`: request timeout in seconds (default `30`).
- `--format json`: prints `{"status": 0|1, "diff": [...]}` (or `{"status": 0, "baseline_saved": true, "label": ..., "path": ...}`).
- Parse, network, timeout, non-JSON response, or invalid-argument errors exit `2`.
- Response bodies are capped at 10 MiB raw and 10 MiB decompressed; larger responses exit `2`.

Baseline files contain the parsed response under `body` and request metadata (`label`, `method`, `url`, `saved_at`, `http_status`, `content_type`) under `meta`.

### `curldiff diff A.json B.json [--ignore ...] [--format text|json]`

Structurally diffs two parsed JSON files. Exit `0` when equal after ignores, `1` when different, `2` on read/parse error. `--format json` prints the diff entry array.

### `curldiff serve [--host 127.0.0.1] [--port 8765]`

Starts a loopback-only single-page UI: paste a curl command, click **Replay**, and inspect a side-by-side panel (green = added, red = removed, yellow = changed). Non-loopback hosts are refused. Requests to `/api/replay` must use `Content-Type: application/json` (otherwise `415`), must have no `Origin` or a same-origin loopback `Origin` (otherwise `403`), and must carry a loopback `Host` header (otherwise `403`).

- `GET /` returns the HTML page.
- `POST /api/replay` accepts JSON `{"curl": "...", "ignore": "...", "save": false}` and returns JSON with a numeric `status` (the exit code) plus either `diff`, `baseline_saved`, or `error`:

```sh
curl -s http://127.0.0.1:8765/api/replay \
  -H 'Content-Type: application/json' \
  -d '{"curl": "curl http://localhost:3000/api/users/1", "ignore": "timestamp"}'
# {"status": 1, "diff": [{"type": "value_changed", "path": "user.name", "from": "Ada", "to": "Grace"}]}
```

## Diff semantics

JSON objects compare key by key; arrays compare index by index. Entries are sorted by `path`.

| Entry type | When | Fields |
| --- | --- | --- |
| `added` | Key exists only in B | `path`, `value` |
| `removed` | Key exists only in A | `path`, `value` |
| `type_changed` | Same key, different JSON type | `path`, `from_type`, `to_type` |
| `value_changed` | Same type, different scalar/value | `path`, `from`, `to` |

Type names are `null`, `boolean`, `number`, `string`, `array`, and `object`. Paths look like `data.items[0].id`; the root path is `""`.

Arrays are aligned by index only. LCS/sequence alignment is future work: inserting an item at the start of an array shifts every following index and shows up as index-wise changes.

## `--ignore`

`--ignore` takes a comma-separated list:

- A bare name matches an object key with that final segment at any depth: `--ignore timestamp,request_id` ignores top-level `timestamp` and `data.request_id`.
- A dotted path (or indexed path) matches that exact path from the root: `--ignore data.meta.ts,items[0].id`.

Ignored fields are removed from both sides before comparison.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Success: baseline saved, or no differences |
| `1` | Structural differences found |
| `2` | Usage, curl parse, file read/parse, or request error |

## Development

```sh
python -m unittest discover -s tests -v
```

See [`docs/AC-REPORT.md`](docs/AC-REPORT.md) for captured acceptance-test runs.

## License

MIT. See [LICENSE](LICENSE).
