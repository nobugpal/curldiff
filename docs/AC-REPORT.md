# Acceptance Criteria Report

Captured from real runs in this worktree on branch `feature/mvp` (fix round 1).

- Python: `3.12.10`
- Platform: `Windows-10-10.0.19045-SP0`
- Test runner: stdlib `unittest`; only local loopback fixtures are used.

## Summary

| AC | Command | Exit code | Result |
| --- | --- | --- | --- |
| AC1 | `python -m unittest tests.test_parse -v` | `0` | PASS |
| AC2 | `python -m unittest tests.test_diff -v` | `0` | PASS |
| AC3 | `python -m unittest tests.test_ignore -v` | `0` | PASS |
| AC4 | `python -m unittest tests.test_replay -v` | `0` | PASS |
| AC5 | `python -m unittest tests.test_exitcodes -v` | `0` | PASS |
| AC6 | `python -m unittest tests.test_serve -v` | `0` | PASS |

## Fix round 1 regression coverage

| Finding | Changed | Regression tests |
| --- | --- | --- |
| F1 CSRF / DNS rebinding | `curldiff/serve.py:194`, `curldiff/serve.py:225`, `curldiff/serve.py:238`, `curldiff/serve.py:263` | `tests.test_serve.ServeTests.test_replay_api_rejects_non_json_cross_origin_and_bad_host` |
| F2 response/decompression cap | `curldiff/replay.py:17`, `curldiff/replay.py:33`, `curldiff/replay.py:61`, `curldiff/replay.py:113` | `tests.test_replay.ReplayTests.test_oversized_raw_body_is_rejected`, `tests.test_replay.ReplayTests.test_oversized_compressed_body_is_rejected`, `tests.test_replay.ReplayTests.test_compressed_body_under_cap_still_decodes` |
| F3 `-G/--get` | `curldiff/curl_parse.py:114`, `curldiff/curl_parse.py:184`, `curldiff/curl_parse.py:223` | `tests.test_parse.ParseTests.test_get_flag_moves_data_to_query` |
| F4 repeated data options | `curldiff/curl_parse.py:183`, `curldiff/curl_parse.py:223` | `tests.test_parse.ParseTests.test_repeated_data_options_accumulate` |

## Full suite

Command:

```sh
python -m unittest discover -s tests -v
```

Exit code: `0`

Captured output:

```text
test_array_element_type_change (test_diff.DiffTests.test_array_element_type_change) ... ok
test_four_typed_entries (test_diff.DiffTests.test_four_typed_entries) ... ok
test_identical_files_exit_zero_with_empty_diff (test_diff.DiffTests.test_identical_files_exit_zero_with_empty_diff) ... ok
test_nested_objects_and_array_indices (test_diff.DiffTests.test_nested_objects_and_array_indices) ... ok
test_text_format_mentions_type_and_path (test_diff.DiffTests.test_text_format_mentions_type_and_path) ... ok
test_diff_equal_is_zero_and_different_is_one (test_exitcodes.ExitCodeTests.test_diff_equal_is_zero_and_different_is_one) ... ok
test_diff_errors_are_two (test_exitcodes.ExitCodeTests.test_diff_errors_are_two) ... ok
test_parse_errors_are_two (test_exitcodes.ExitCodeTests.test_parse_errors_are_two) ... ok
test_parse_success_is_zero (test_exitcodes.ExitCodeTests.test_parse_success_is_zero) ... ok
test_replay_request_and_parse_errors_are_two (test_exitcodes.ExitCodeTests.test_replay_request_and_parse_errors_are_two) ... ok
test_serve_refuses_non_loopback_host (test_exitcodes.ExitCodeTests.test_serve_refuses_non_loopback_host) ... ok
test_dotted_path_matches_exact_path_only (test_ignore.IgnoreTests.test_dotted_path_matches_exact_path_only) ... ok
test_final_segment_inside_array_and_indexed_path (test_ignore.IgnoreTests.test_final_segment_inside_array_and_indexed_path) ... ok
test_ignore_top_level_and_nested_final_segment (test_ignore.IgnoreTests.test_ignore_top_level_and_nested_final_segment) ... ok
test_attached_short_option_values (test_parse.ParseTests.test_attached_short_option_values) ... ok
test_bare_url_after_flags (test_parse.ParseTests.test_bare_url_after_flags) ... ok
test_basic_auth (test_parse.ParseTests.test_basic_auth) ... ok
test_compressed_adds_accept_encoding (test_parse.ParseTests.test_compressed_adds_accept_encoding) ... ok
test_data_variants (test_parse.ParseTests.test_data_variants) ... ok
test_fixture_curl (test_parse.ParseTests.test_fixture_curl) ... ok
test_get_flag_moves_data_to_query (test_parse.ParseTests.test_get_flag_moves_data_to_query) ... ok
test_method_defaults (test_parse.ParseTests.test_method_defaults) ... ok
test_repeated_data_options_accumulate (test_parse.ParseTests.test_repeated_data_options_accumulate) ... ok
test_unknown_flags_taking_values_do_not_crash (test_parse.ParseTests.test_unknown_flags_taking_values_do_not_crash) ... ok
test_unparseable_input_exits_two (test_parse.ParseTests.test_unparseable_input_exits_two) ... ok
test_url_and_double_quoted_arguments (test_parse.ParseTests.test_url_and_double_quoted_arguments) ... ok
test_compressed_body_under_cap_still_decodes (test_replay.ReplayTests.test_compressed_body_under_cap_still_decodes) ... ok
test_oversized_compressed_body_is_rejected (test_replay.ReplayTests.test_oversized_compressed_body_is_rejected) ... ok
test_oversized_raw_body_is_rejected (test_replay.ReplayTests.test_oversized_raw_body_is_rejected) ... ok
test_replay_ignore_and_default_label (test_replay.ReplayTests.test_replay_ignore_and_default_label) ... ok
test_replay_invalid_timeout_and_label_exit_two (test_replay.ReplayTests.test_replay_invalid_timeout_and_label_exit_two) ... ok
test_replay_posts_headers_and_body (test_replay.ReplayTests.test_replay_posts_headers_and_body) ... ok
test_replay_saves_baseline_diffs_and_resaves (test_replay.ReplayTests.test_replay_saves_baseline_diffs_and_resaves) ... ok
test_api_rejects_bad_requests (test_serve.ServeTests.test_api_rejects_bad_requests) ... ok
test_replay_api_rejects_non_json_cross_origin_and_bad_host (test_serve.ServeTests.test_replay_api_rejects_non_json_cross_origin_and_bad_host) ... ok
test_serve_page_and_replay_api (test_serve.ServeTests.test_serve_page_and_replay_api) ... ok

----------------------------------------------------------------------
Ran 36 tests in 19.811s

OK
```

## AC1 — Parse

Fixture curl parses to POST, URL, both headers, and body; -G moves data to the query; repeated data options accumulate.

Command:

```sh
python -m unittest tests.test_parse -v
```

Exit code: `0`

Captured output:

```text
test_attached_short_option_values (tests.test_parse.ParseTests.test_attached_short_option_values) ... ok
test_bare_url_after_flags (tests.test_parse.ParseTests.test_bare_url_after_flags) ... ok
test_basic_auth (tests.test_parse.ParseTests.test_basic_auth) ... ok
test_compressed_adds_accept_encoding (tests.test_parse.ParseTests.test_compressed_adds_accept_encoding) ... ok
test_data_variants (tests.test_parse.ParseTests.test_data_variants) ... ok
test_fixture_curl (tests.test_parse.ParseTests.test_fixture_curl) ... ok
test_get_flag_moves_data_to_query (tests.test_parse.ParseTests.test_get_flag_moves_data_to_query) ... ok
test_method_defaults (tests.test_parse.ParseTests.test_method_defaults) ... ok
test_repeated_data_options_accumulate (tests.test_parse.ParseTests.test_repeated_data_options_accumulate) ... ok
test_unknown_flags_taking_values_do_not_crash (tests.test_parse.ParseTests.test_unknown_flags_taking_values_do_not_crash) ... ok
test_unparseable_input_exits_two (tests.test_parse.ParseTests.test_unparseable_input_exits_two) ... ok
test_url_and_double_quoted_arguments (tests.test_parse.ParseTests.test_url_and_double_quoted_arguments) ... ok

----------------------------------------------------------------------
Ran 12 tests in 2.919s

OK
```

## AC2 — Diff

Four typed diff entries at the right paths; identical files produce an empty diff.

Command:

```sh
python -m unittest tests.test_diff -v
```

Exit code: `0`

Captured output:

```text
test_array_element_type_change (tests.test_diff.DiffTests.test_array_element_type_change) ... ok
test_four_typed_entries (tests.test_diff.DiffTests.test_four_typed_entries) ... ok
test_identical_files_exit_zero_with_empty_diff (tests.test_diff.DiffTests.test_identical_files_exit_zero_with_empty_diff) ... ok
test_nested_objects_and_array_indices (tests.test_diff.DiffTests.test_nested_objects_and_array_indices) ... ok
test_text_format_mentions_type_and_path (tests.test_diff.DiffTests.test_text_format_mentions_type_and_path) ... ok

----------------------------------------------------------------------
Ran 5 tests in 0.722s

OK
```

## AC3 — Ignore

Final-segment and dotted-path ignores suppress only the requested fields.

Command:

```sh
python -m unittest tests.test_ignore -v
```

Exit code: `0`

Captured output:

```text
test_dotted_path_matches_exact_path_only (tests.test_ignore.IgnoreTests.test_dotted_path_matches_exact_path_only) ... ok
test_final_segment_inside_array_and_indexed_path (tests.test_ignore.IgnoreTests.test_final_segment_inside_array_and_indexed_path) ... ok
test_ignore_top_level_and_nested_final_segment (tests.test_ignore.IgnoreTests.test_ignore_top_level_and_nested_final_segment) ... ok

----------------------------------------------------------------------
Ran 3 tests in 1.033s

OK
```

## AC4 — Replay + baseline

First replay saves a baseline; changed response exits 1; --save resets it; oversized raw/compressed responses are rejected.

Command:

```sh
python -m unittest tests.test_replay -v
```

Exit code: `0`

Captured output:

```text
test_compressed_body_under_cap_still_decodes (tests.test_replay.ReplayTests.test_compressed_body_under_cap_still_decodes) ... ok
test_oversized_compressed_body_is_rejected (tests.test_replay.ReplayTests.test_oversized_compressed_body_is_rejected) ... ok
test_oversized_raw_body_is_rejected (tests.test_replay.ReplayTests.test_oversized_raw_body_is_rejected) ... ok
test_replay_ignore_and_default_label (tests.test_replay.ReplayTests.test_replay_ignore_and_default_label) ... ok
test_replay_invalid_timeout_and_label_exit_two (tests.test_replay.ReplayTests.test_replay_invalid_timeout_and_label_exit_two) ... ok
test_replay_posts_headers_and_body (tests.test_replay.ReplayTests.test_replay_posts_headers_and_body) ... ok
test_replay_saves_baseline_diffs_and_resaves (tests.test_replay.ReplayTests.test_replay_saves_baseline_diffs_and_resaves) ... ok

----------------------------------------------------------------------
Ran 7 tests in 7.430s

OK
```

## AC5 — Exit codes

0, 1, and 2 verified through subprocess CLI calls.

Command:

```sh
python -m unittest tests.test_exitcodes -v
```

Exit code: `0`

Captured output:

```text
test_diff_equal_is_zero_and_different_is_one (tests.test_exitcodes.ExitCodeTests.test_diff_equal_is_zero_and_different_is_one) ... ok
test_diff_errors_are_two (tests.test_exitcodes.ExitCodeTests.test_diff_errors_are_two) ... ok
test_parse_errors_are_two (tests.test_exitcodes.ExitCodeTests.test_parse_errors_are_two) ... ok
test_parse_success_is_zero (tests.test_exitcodes.ExitCodeTests.test_parse_success_is_zero) ... ok
test_replay_request_and_parse_errors_are_two (tests.test_exitcodes.ExitCodeTests.test_replay_request_and_parse_errors_are_two) ... ok
test_serve_refuses_non_loopback_host (tests.test_exitcodes.ExitCodeTests.test_serve_refuses_non_loopback_host) ... ok

----------------------------------------------------------------------
Ran 6 tests in 3.474s

OK
```

## AC6 — Serve

GET / serves HTML with a textarea; POST /api/replay returns diff JSON; CSRF/Host checks reject bad requests; server shuts down.

Command:

```sh
python -m unittest tests.test_serve -v
```

Exit code: `0`

Captured output:

```text
test_api_rejects_bad_requests (tests.test_serve.ServeTests.test_api_rejects_bad_requests) ... ok
test_replay_api_rejects_non_json_cross_origin_and_bad_host (tests.test_serve.ServeTests.test_replay_api_rejects_non_json_cross_origin_and_bad_host) ... ok
test_serve_page_and_replay_api (tests.test_serve.ServeTests.test_serve_page_and_replay_api) ... ok

----------------------------------------------------------------------
Ran 3 tests in 2.838s

OK
```

## Round 2 — black-box acceptance

Captured on branch `feature/polish` using the installed `curldiff` console script from a fresh venv.

- Pinned SHA: `4351717aa9ed203ce300a766e216bd6d5bb1c87d`
- Python: `3.12.10`
- Platform: `Windows-10-10.0.19045-SP0`
- pip index: `https://pypi.tuna.tsinghua.edu.cn/simple` (pip's configured index on this machine)
- Temp venv: `%TEMP%\curldiff-venv` (removed after capture)
- Fixture: stdlib `http.server.ThreadingHTTPServer` bound to `127.0.0.1:<free port>`; returns JSON read from a state file (rewritten between replays), plus `/api/html` (non-JSON body) and `/api/slow` (sleeps 2s). Server script/state under `%TEMP%\curldiff-ac` (removed after capture).

### R2.1 — Fresh venv + `pip install .`

Commands:

```sh
python -m venv "$TEMP/curldiff-venv"
"$TEMP/curldiff-venv/Scripts/python.exe" --version
"$TEMP/curldiff-venv/Scripts/python.exe" -m pip install .
```

Exit code: `0` (venv creation, pip install)

Captured output:

```text
Python 3.12.10
Looking in indexes: https://pypi.tuna.tsinghua.edu.cn/simple
Processing e:\orcaworkspaces\curldiff\curldiff-polish
  Installing build dependencies: started
  Installing build dependencies: finished with status 'done'
  Getting requirements to build wheel: started
  Getting requirements to build wheel: finished with status 'done'
  Preparing metadata (pyproject.toml): started
  Preparing metadata (pyproject.toml): finished with status 'done'
Building wheels for collected packages: curldiff
  Building wheel for curldiff (pyproject.toml): started
  Building wheel for curldiff (pyproject.toml): finished with status 'done'
  Created wheel for curldiff: filename=curldiff-0.1.0-py3-none-any.whl size=19885 sha256=bc8df0e33a09e156e7e67d6391b7510004c52af51124893144608627ed49b205
  Stored in directory: c:\users\admin\appdata\local\pip\cache\wheels\cb\3c\e5\4ae71d635b916501136494c923c569cb119b37ed9257e2350b
Successfully built curldiff
Installing collected packages: curldiff
Successfully installed curldiff-0.1.0
```

Installed console script on `PATH` (`%TEMP%\curldiff-venv\Scripts` prepended) and version check:

```text
$ command -v curldiff
\Users\admin\AppData\Local\Temp/curldiff-venv/Scripts/curldiff
[exit code: 0]

$ curldiff --version
curldiff 0.1.0
[exit code: 0]
```

### R2.2 — Replay: baseline saved → structured diff → `--save` → `--ignore`

Baseline response (state file):

```json
{"user": {"id": 7, "name": "Ada"}, "timestamp": "2026-01-01T00:00:00Z", "active": true, "roles": ["admin"]}
```

```text
$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo
baseline saved
[exit code: 0]

$ cat .curldiff/baselines/demo.json
{
  "meta": {
    "label": "demo",
    "method": "GET",
    "url": "http://127.0.0.1:49973/api/user",
    "saved_at": "2026-12-16T10:31:21Z",
    "http_status": 200,
    "content_type": "application/json"
  },
  "body": {
    "user": {
      "id": 7,
      "name": "Ada"
    },
    "timestamp": "2026-01-01T00:00:00Z",
    "active": true,
    "roles": [
      "admin"
    ]
  }
}
```

Server response changed (`name` value, field added, field removed, field type changed, `timestamp` bumped):

```json
{"user": {"id": 7, "name": "Grace"}, "timestamp": "2026-01-02T00:00:00Z", "active": "yes", "email": "grace@example.com"}
```

```text
$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo
type_changed active: boolean -> string
added email: "grace@example.com"
removed roles: ["admin"]
value_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"
value_changed user.name: "Ada" -> "Grace"
[exit code: 1]
```

Colored terminal output (`--color`, ANSI escapes shown with `cat -v`; the exit status is captured from `curldiff` via `${PIPESTATUS[0]}` so the pipeline does not mask exit `1`):

```text
$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo --color | cat -v; echo "[exit code: ${PIPESTATUS[0]}]"
^[[33mtype_changed active: boolean -> string^[[0m
^[[32madded email: "grace@example.com"^[[0m
^[[31mremoved roles: ["admin"]^[[0m
^[[33mvalue_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"^[[0m
^[[33mvalue_changed user.name: "Ada" -> "Grace"^[[0m
[exit code: 1]
```

Piped plain output and `NO_COLOR=1` carry no escape sequences (verified with `cat -v`); TTY auto-coloring is covered by `tests.test_polish.ColorTests.test_cli_tty_output_is_colored_automatically`.

Structured JSON output:

```text
$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo --json
{
  "status": 1,
  "diff": [
    {"type": "type_changed", "path": "active", "from_type": "boolean", "to_type": "string"},
    {"type": "added", "path": "email", "value": "grace@example.com"},
    {"type": "removed", "path": "roles", "value": ["admin"]},
    {"type": "value_changed", "path": "timestamp", "from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z"},
    {"type": "value_changed", "path": "user.name", "from": "Ada", "to": "Grace"}
  ]
}
[exit code: 1]
```

Accept the new response with `--save`, then change only `timestamp` and replay with `--ignore timestamp`:

```text
$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo --save
baseline saved
[exit code: 0]

$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo
value_changed timestamp: "2026-01-02T00:00:00Z" -> "2026-01-03T00:00:00Z"
[exit code: 1]

$ curldiff replay -c "curl http://127.0.0.1:49973/api/user" --label demo --ignore timestamp
no differences
[exit code: 0]
```

### R2.3 — Local `serve` UI

```text
$ curldiff serve --host 127.0.0.1 --port 49977
curldiff serve listening on http://127.0.0.1:49977

$ curl -s -o page.html -w '%{http_code} %{content_type}\n' http://127.0.0.1:49977/
200 text/html; charset=utf-8
page has textarea: 1  has Replay button: 1  has ignore input: 1  has save checkbox: 1

$ curl -s http://127.0.0.1:49977/api/replay \
    -H 'Content-Type: application/json' \
    -d '{"curl":"curl http://127.0.0.1:49974/api/user","save":false}'
{"status": 0, "baseline_saved": true, "label": "get-http-127-0-0-1-49974-api-user", "path": ".curldiff\\baselines\\get-http-127-0-0-1-49974-api-user.json"}

# fixture payload changed from {"service": "curldiff", "count": 1} to count: 2
$ curl -s http://127.0.0.1:49977/api/replay \
    -H 'Content-Type: application/json' \
    -d '{"curl":"curl http://127.0.0.1:49974/api/user"}'
{"status": 1, "diff": [{"type": "value_changed", "path": "count", "from": 1, "to": 2}]}
```

### R2.4 — Friendly errors (exit 2, one line, no traceback)

```text
$ curldiff replay -c "curl http://127.0.0.1:49973/api/html" --label html
curldiff: response is not valid JSON: Expecting value: line 1 column 1 (char 0)
[exit code: 2]

$ curldiff replay -c "curl http://127.0.0.1:<closed-port>/api/user" --label refused --timeout 10
curldiff: request failed: [WinError 10061] 由于目标计算机积极拒绝，无法连接。
[exit code: 2]

$ curldiff replay -c "curl http://127.0.0.1:49973/api/slow" --label slow --timeout 0.5
curldiff: request failed: timed out
[exit code: 2]
```

### R2.5 — Cleanup

Temporary venv `%TEMP%\curldiff-venv`, fixture directory `%TEMP%\curldiff-ac`, and all loopback servers were terminated/removed after capture.

### R2.6 — Unit suite

Command:

```sh
python -m unittest discover -s tests -v
```

Exit code: `0`

Captured summary:

```text
test_version_flag (test_polish.CliUxTests.test_version_flag) ... ok
...
test_replay_api_rejects_non_json_cross_origin_and_bad_host (test_serve.ServeTests.test_replay_api_rejects_non_json_cross_origin_and_bad_host) ... ok
test_serve_page_and_replay_api (test_serve.ServeTests.test_serve_page_and_replay_api) ... ok

----------------------------------------------------------------------
Ran 52 tests in 28.453s

OK
```

(36 pre-existing tests + 16 new tests in `tests/test_polish.py`.)

## Round 3 — fix round 2 (codex review findings)

Captured on branch `feature/polish` using the installed `curldiff` console script from a fresh venv.

- Pinned SHA: `b5f5fa6d0815bafc6dd225a8771186c737bfda4f` (code + tests; docs follow in the next commit)
- Python: `3.12.10`
- Platform: `Windows-10-10.0.19045-SP0`
- pip index: `https://pypi.tuna.tsinghua.edu.cn/simple`
- Temp venv: `%TEMP%\curldiff-venv` (removed after capture)
- Fixture: stdlib `http.server.ThreadingHTTPServer` on `127.0.0.1:<free port>` (state file rewritten between replays; `/api/html` non-JSON, `/api/slow` sleeps 2s). Scripts/state under `%TEMP%\curldiff-r3` (removed after capture).

### R3.1 — Regression tests fail on the reviewed SHA

Verified against a `git archive 4351717aa9ed203ce300a766e216bd6d5bb1c87d` copy (new `tests/` overlaid) on the same Python:

```text
$ python -m unittest tests.test_review_fixes.TimeoutValidationTests \
    tests.test_review_fixes.EscapeInjectionTests \
    tests.test_review_fixes.CurlValidationTests \
    tests.test_review_fixes.UnknownOptionUrlTests \
    tests.test_review_fixes.ColorSetupTests
...
Ran 10 tests in 3.526s
FAILED (failures=17)

failures by test (subtests counted):
      1 FAIL: test_auto_color_disabled_when_windows_vt_setup_fails
      3 FAIL: test_control_characters_in_keys_are_escaped_in_text_output
      1 FAIL: test_forced_color_runs_windows_vt_setup_on_a_tty
      3 FAIL: test_invalid_header_names_are_rejected
      3 FAIL: test_invalid_methods_are_rejected
      4 FAIL: test_non_finite_and_huge_timeouts_exit_two
      1 FAIL: test_second_positional_url_is_rejected_and_url_option_still_overrides
      1 FAIL: test_url_shaped_unknown_option_value_does_not_replace_target
```

The same classes pass at the pinned SHA (see R3.10).

### R3.2 — Fresh venv install + version

```sh
rm -rf "$TEMP/curldiff-venv"
python -m venv "$TEMP/curldiff-venv"
"$TEMP/curldiff-venv/Scripts/python.exe" -m pip install -q .
export PATH="$TEMP/curldiff-venv/Scripts:$PATH"
```

```text
$ command -v curldiff
\Users\admin\AppData\Local\Temp/curldiff-venv/Scripts/curldiff
[exit code: 0]

$ curldiff --version
curldiff 0.1.0
[exit code: 0]
```

### R3.3 — Replay + structured diff

Baseline (`{"user": {"id": 7, "name": "Ada"}, "timestamp": "2026-01-01T00:00:00Z", "active": true, "roles": ["admin"]}`), then changed payload (`name: Grace`, `active: "yes"`, added `email`, removed `roles`, bumped `timestamp`):

```text
$ curldiff replay -c "curl http://127.0.0.1:60637/api/user" --label demo
baseline saved
[exit code: 0]

$ curldiff replay -c "curl http://127.0.0.1:60637/api/user" --label demo
type_changed active: boolean -> string
added email: "grace@example.com"
removed roles: ["admin"]
value_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"
value_changed user.name: "Ada" -> "Grace"
[exit code: 1]

$ curldiff replay -c "curl http://127.0.0.1:60637/api/user" --label demo --json
{
  "status": 1,
  "diff": [
    {"type": "type_changed", "path": "active", "from_type": "boolean", "to_type": "string"},
    {"type": "added", "path": "email", "value": "grace@example.com"},
    {"type": "removed", "path": "roles", "value": ["admin"]},
    {"type": "value_changed", "path": "timestamp", "from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z"},
    {"type": "value_changed", "path": "user.name", "from": "Ada", "to": "Grace"}
  ]
}
[exit code: 1]
```

### R3.4 — Color pipeline with `set -o pipefail`

```text
$ set -o pipefail
$ curldiff replay -c "curl http://127.0.0.1:60637/api/user" --label demo --color | cat -v
^[[33mtype_changed active: boolean -> string^[[0m
^[[32madded email: "grace@example.com"^[[0m
^[[31mremoved roles: ["admin"]^[[0m
^[[33mvalue_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"^[[0m
^[[33mvalue_changed user.name: "Ada" -> "Grace"^[[0m
[exit code: 1]
```

### R3.5 — P1: timeout validation

```text
$ curldiff replay -c 'curl http://127.0.0.1:1/' --timeout=inf
curldiff: timeout must be a finite number
[exit code: 2]

$ curldiff replay -c 'curl http://127.0.0.1:1/' --timeout=nan
curldiff: timeout must be a finite number
[exit code: 2]

$ curldiff replay -c 'curl http://127.0.0.1:1/' --timeout=0
curldiff: timeout must be greater than zero
[exit code: 2]

$ curldiff replay -c 'curl http://127.0.0.1:1/' --timeout=-1
curldiff: timeout must be greater than zero
[exit code: 2]

$ curldiff replay -c 'curl http://127.0.0.1:1/' --timeout=1e20
curldiff: timeout is too large for this platform: 1e+20
[exit code: 2]

$ curldiff replay -c 'curl http://127.0.0.1:1/' --timeout=1e100
curldiff: timeout is too large for this platform: 1e+100
[exit code: 2]
```

### R3.6 — P2a: terminal escape injection in JSON keys

Files contain keys `"key\u001b[31m"` and `"line\nbreak"`.

```text
$ NO_COLOR=1 curldiff diff before.json after.json --no-color
value_changed key\x1b[31m: 1 -> 2
value_changed line\nbreak: "old\u001b[0m" -> "new"
[exit code: 1]

$ set -o pipefail
$ NO_COLOR=1 curldiff diff before.json after.json --no-color | cat -v
value_changed key\x1b[31m: 1 -> 2^M
value_changed line\nbreak: "old\u001b[0m" -> "new"^M
[exit code: 1]
```

No raw ESC byte appears in the text output (`cat -v` shows the literal `\x1b` / `\u001b` escapes, not `^[`); `--json` still parses back to the original key paths.

### R3.7 — P2b: header name / method validation

```text
$ curldiff parse -c "curl -H 'Bad Name: value' 'http://host/api/x'"
curldiff: invalid header name: 'Bad Name'
[exit code: 2]

$ curldiff parse -c "curl -H ': value' 'http://host/api/x'"
curldiff: header name cannot be empty
[exit code: 2]

$ curldiff parse -c "curl -X 'BAD METHOD' 'http://host/api/x'"
curldiff: invalid request method: 'BAD METHOD'
[exit code: 2]

$ curldiff parse -c "curl -X 'GET\tPOST' 'http://host/api/x'"
curldiff: invalid request method: 'GET\tPOST'
[exit code: 2]
```

### R3.8 — P2c: URL-shaped unknown option value

```text
$ curldiff parse -c "curl http://host/ok --unknown https://example.test/value"
curldiff: multiple URLs are not supported: 'https://example.test/value'
[exit code: 2]
```

`curl http://host/one --url http://host/two` still parses with `url == "http://host/two"` (explicit `--url` override; covered by `tests.test_review_fixes.UnknownOptionUrlTests`).

### R3.9 — Local `serve` UI

```text
$ curldiff serve --host 127.0.0.1 --port 60912
curldiff serve listening on http://127.0.0.1:60912

$ curl -s -o page.html -w '%{http_code} %{content_type}\n' http://127.0.0.1:60912/
200 text/html; charset=utf-8

$ curl -s http://127.0.0.1:60912/api/replay \
    -H 'Content-Type: application/json' \
    -d '{"curl":"curl http://127.0.0.1:60913/api/user"}'
{"status": 0, "baseline_saved": true, "label": "get-http-127-0-0-1-60913-api-user", "path": ".curldiff\\baselines\\get-http-127-0-0-1-60913-api-user.json"}

# fixture payload changed from {"service": "curldiff", "count": 1} to count: 2
$ curl -s http://127.0.0.1:60912/api/replay \
    -H 'Content-Type: application/json' \
    -d '{"curl":"curl http://127.0.0.1:60913/api/user"}'
{"status": 1, "diff": [{"type": "value_changed", "path": "count", "from": 1, "to": 2}]}
```

### R3.10 — Friendly non-JSON / timeout still exit 2

```text
$ curldiff replay -c "curl http://127.0.0.1:60637/api/html" --label html
curldiff: response is not valid JSON: Expecting value: line 1 column 1 (char 0)
[exit code: 2]

$ curldiff replay -c "curl http://127.0.0.1:60637/api/slow" --label slow --timeout=0.5
curldiff: request failed: timed out
[exit code: 2]
```

### R3.11 — Full unit suite

Command:

```sh
python -m unittest discover -s tests -v
```

Exit code: `0`

```text
...
----------------------------------------------------------------------
Ran 65 tests in 44.237s

OK
```

(36 pre-existing tests + 16 in `tests/test_polish.py` + 13 in `tests/test_review_fixes.py`.)

### R3.12 — Cleanup

Temporary venv `%TEMP%\curldiff-venv`, fixture directory `%TEMP%\curldiff-r3`, extracted reviewed-SHA copy `%TEMP%\curldiff-old4351717`, and all loopback servers were terminated/removed after capture.

## Round 4 — UX polish & professional visual feedback

Captured on branch `feature/polish` using the installed `curldiff` console script from a fresh venv against a local stdlib HTTP fixture.

- Pinned SHA: `1e8acf979454f1d1336b31e06f95a43ba20d4884` (final Round 4 HEAD; code + tests + README at `1322a75f74fd4da56621357934236afc4b72b6ac`, this document at `1e8acf9`)
- Python: `3.12.10`
- Platform: `Windows-10-10.0.19045-SP0`
- pip index: `https://pypi.tuna.tsinghua.edu.cn/simple`
- Temp venv: `%TEMP%\curldiff-r4\venv` (removed after capture)
- Fixture: stdlib `http.server.ThreadingHTTPServer` on `127.0.0.1:<free port>`; `/api/user` reads JSON from a state file rewritten between replays, `/api/html` returns HTML (non-JSON), `/api/slow` sleeps 2s. Script under `%TEMP%\curldiff-r4` (removed after capture).
- Commands run with `PYTHONUTF8=1` so UTF-8 icons render; the cp1252/ascii fallback runs explicitly set `PYTHONUTF8=0 PYTHONIOENCODING=<enc>`.

### R4.1 — Fresh venv install + version

```sh
python -m venv "$TEMP/curldiff-r4/venv"
"$TEMP/curldiff-r4/venv/Scripts/python.exe" -m pip install -q .
```

Exit code: `0` (venv creation, pip install); `curldiff --version` → `curldiff 0.1.0` (exit `0`).

### R4.2 — Real terminal runs (icons, summary panel, JSON purity, fallback, guidance, serve)

```text
$ curldiff --version
curldiff 0.1.0
[exit code: 0]
$ curldiff replay -c "curl http://127.0.0.1:54099/api/user" --label demo
✔ baseline saved  GET http://127.0.0.1:54099/api/user  (32 ms, 5 fields)
[exit code: 0]

$ curldiff replay -c "curl http://127.0.0.1:54099/api/user" --label demo --ignore timestamp
✔ no differences  (39 ms, 5 fields compared · 1 ignored)
[exit code: 0]

$ curldiff replay -c "curl http://127.0.0.1:54099/api/user" --label demo
⚠ 5 differences  (40 ms, 5 fields compared)
  ! type_changed active: boolean -> string
  ✚ added email: "grace@example.com"
  ✖ removed roles: ["admin"]
  ~ value_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"
  ~ value_changed user.name: "Ada" -> "Grace"
  summary: 1 added · 1 removed · 2 value_changed · 1 type_changed · 0 ignored · 40 ms
[exit code: 1]

$ curldiff replay -c "curl http://127.0.0.1:54099/api/user" --label demo --json
{
  "status": 1,
  "diff": [
    {
      "type": "type_changed",
      "path": "active",
      "from_type": "boolean",
      "to_type": "string"
    },
    {
      "type": "added",
      "path": "email",
      "value": "grace@example.com"
    },
    {
      "type": "removed",
      "path": "roles",
      "value": [
        "admin"
      ]
    },
    {
      "type": "value_changed",
      "path": "timestamp",
      "from": "2026-01-01T00:00:00Z",
      "to": "2026-01-02T00:00:00Z"
    },
    {
      "type": "value_changed",
      "path": "user.name",
      "from": "Ada",
      "to": "Grace"
    }
  ]
}
[exit code: 1]

$ set -o pipefail; curldiff replay -c "curl http://127.0.0.1:54099/api/user" --label demo --color | cat -v
^[[33mM-bM-^ZM- ^[[0m 5 differences  (39 ms, 5 fields compared)^M
  ^[[33m! type_changed active: boolean -> string^[[0m^M
  ^[[32mM-bM-^\M-^Z added email: "grace@example.com"^[[0m^M
  ^[[31mM-bM-^\M-^V removed roles: ["admin"]^[[0m^M
  ^[[33m~ value_changed timestamp: "2026-01-01T00:00:00Z" -> "2026-01-02T00:00:00Z"^[[0m^M
  ^[[33m~ value_changed user.name: "Ada" -> "Grace"^[[0m^M
  summary: 1 added M-BM-7 1 removed M-BM-7 2 value_changed M-BM-7 1 type_changed M-BM-7 0 ignored M-BM-7 39 ms^M
[exit code: 1]

$ curldiff parse -c "curl -X POST 'http://localhost:3000/api/items' -H 'Content-Type: application/json' -H 'X-Token: abc' -d '{\"name\": \"widget\"}'" --format text
✔ parsed POST http://localhost:3000/api/items  (2 headers, 18-byte body, 0 ms)
[exit code: 0]

$ PYTHONUTF8=0 PYTHONIOENCODING=cp1252 curldiff diff a.json b.json
[!] 2 differences  (1 ms, 2 fields compared)

  ~ value_changed café: "old" -> "new"

  ~ value_changed value: 1 -> 2

  summary: 0 added | 0 removed | 2 value_changed | 0 type_changed | 0 ignored | 1 ms

[exit code: 1]

$ PYTHONUTF8=0 PYTHONIOENCODING=ascii curldiff diff a.json b.json
[!] 2 differences  (1 ms, 2 fields compared)

  ~ value_changed caf\xe9: "old" -> "new"

  ~ value_changed value: 1 -> 2

  summary: 0 added | 0 removed | 2 value_changed | 0 type_changed | 0 ignored | 1 ms

[exit code: 1]

$ curldiff 
curldiff 0.1.0 — replay a curl command and see exactly which JSON fields changed.

No login. No cloud. Zero collection setup.

Examples:
  curldiff parse -c "curl 'http://localhost:3000/api/users/1'"
  curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --label users
  curldiff serve
  curldiff diff baseline.json current.json

Run 'curldiff --help' for all commands and options.
[exit code: 2]

$ curldiff replay -c "curl http://127.0.0.1:54099/api/user" --bogus
curldiff: error: unrecognized arguments: --bogus
Try: curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --label users
Run 'curldiff --help' for all options.
[exit code: 2]

$ curldiff parse -c "curl -H 'NoColon' 'http://host/'"
curldiff: header must look like 'Name: value': 'NoColon'
Try: curldiff parse -c "curl 'http://localhost:3000/api/users/1'"
[exit code: 2]

$ curldiff diff missing-baseline.json current.json
curldiff: cannot read missing-baseline.json: [Errno 2] No such file or directory: 'missing-baseline.json'
Try: Check the file path, then run: curldiff diff baseline.json current.json
[exit code: 2]

$ curldiff serve --host 0.0.0.0
curldiff: refusing to bind non-loopback host '0.0.0.0': the UI can replay arbitrary curls and write baselines, so it only listens on loopback
Try: curldiff serve --host 127.0.0.1
[exit code: 2]

$ curldiff replay -c "curl http://127.0.0.1:54099/api/html" --label html
curldiff: response is not valid JSON: Expecting value: line 1 column 1 (char 0) (curldiff diffs JSON responses only)
Try: curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --label users
[exit code: 2]

$ curldiff serve --host 127.0.0.1 --port 54123
GET / -> 200 text/html; charset=utf-8
dashboard markers: Paste a curl command and press Replay=yes, Replaying…=yes, aria-busy=yes, id="summary"=yes, count-added=yes, count-removed=yes, count-changed=yes, count-type_changed=yes, Ctrl+Enter=yes

$ curl -s http://127.0.0.1:54123/api/replay -H 'Content-Type: application/json' -d '{"curl": "curl -X GET ...?serve=1"}'
{"status": 0, "baseline_saved": true, "label": "get-http-127-0-0-1-54099-api-user-serve-1", "path": ".curldiff\\baselines\\get-http-127-0-0-1-54099-api-user-serve-1.json"}
[http 200]
$ curl -s http://127.0.0.1:54123/api/replay -H 'Content-Type: application/json' -d '{"curl": "curl -X GET ...?serve=1"}'
{"status": 1, "diff": [{"type": "type_changed", "path": "active", "from_type": "boolean", "to_type": "string"}, {"type": "added", "path": "email", "value": "grace@example.com"}, {"type": "removed", "path": "roles", "value": ["admin"]}, {"type": "value_changed", "path": "timestamp", "from": "2026-01-01T00:00:00Z", "to": "2026-01-02T00:00:00Z"}, {"type": "value_changed", "path": "user.name", "from": "Ada", "to": "Grace"}]}
[http 200]

$ curl -s http://127.0.0.1:54123/api/replay -H 'Host: evil.example' -H 'Content-Type: application/json' -d '{...}'
{"status": 2, "error": "forbidden host: curldiff serve only accepts loopback Host headers", "hint": "curldiff serve --host 127.0.0.1 --port 8765"}
[http 403]

$ curl -s http://127.0.0.1:54123/api/replay -H 'Content-Type: text/plain' -d '{...}'
{"status": 2, "error": "Content-Type must be application/json", "hint": "curl -X POST http://127.0.0.1:8765/api/replay -H 'Content-Type: application/json' -d '{\"curl\": \"curl http://localhost:3000/api/users/1\"}'"}
[http 415]

$ curl -s http://127.0.0.1:54123/api/replay -H 'Origin: http://evil.example' -H 'Content-Type: application/json' -d '{...}'
{"status": 2, "error": "forbidden origin: cross-origin requests are rejected to protect local baselines", "hint": "Open http://127.0.0.1:54123/ directly instead of calling the API cross-origin"}
[http 403]
```

### R4.3 — Full unit suite

Command:

```sh
python -m unittest discover -s tests -v
```

Exit code: `0`

```text
...
----------------------------------------------------------------------
Ran 79 tests in 35.523s

OK
```

(36 pre-existing tests + 16 in `tests/test_polish.py` + 13 in `tests/test_review_fixes.py` + 14 in `tests/test_ux_polish.py`.)

### R4.4 — Cleanup

Temporary venv and fixture state under `%TEMP%\curldiff-r4`, plus all loopback servers, were terminated/removed after capture.

## Round 5 — fix round 4 review findings

Captured on branch `feature/polish` using the installed `curldiff` console script from a fresh venv against a local stdlib HTTP fixture.

- Pinned SHA: `2fbbc8502b40e7cbb02698b994d2596e72abe5a6` (code + tests + README; this document follows in the docs commit)
- Python: `3.12.10`
- Platform: `Windows-10-10.0.19045-SP0`
- pip index: `https://pypi.tuna.tsinghua.edu.cn/simple`
- Temp venv: `%TEMP%\curldiff-r5\venv` (removed after capture)
- Fixture: stdlib `http.server.ThreadingHTTPServer` on `127.0.0.1:<free port>`; `/api/deep` returns a 600-level nested JSON array (`[[[…0…]]]`), `/api/nonfinite` returns `{"added": 1e400}` (JSON `inf`), and other paths return a state payload. Script under `%TEMP%\curldiff-r5` (removed after capture).
- Commands run with `PYTHONUTF8=1` unless an explicit fallback encoding is shown.

### R5.1 — Fresh venv install + version

```sh
python -m venv "$TEMP/curldiff-r5/venv"
"$TEMP/curldiff-r5/venv/Scripts/python.exe" -m pip install -q .
```

Exit code: `0` (venv creation, pip install); `curldiff --version` → `curldiff 0.1.0` (exit `0`).

### R5.2 — Real terminal runs (deep JSON, counters, non-finite policy, error markers, dynamic serve hints)

```text
$ curldiff --version
curldiff 0.1.0
[exit code: 0]

$ curldiff replay -c "curl http://127.0.0.1:51860/api/deep" --label deep --json
{
  "status": 0,
  "baseline_saved": true,
  "label": "deep",
  "path": ".curldiff\\baselines\\deep.json"
}
[exit code: 0]

$ curldiff replay -c "curl http://127.0.0.1:51860/api/deep" --label deep
✔ no differences  (36 ms, 1 field compared)
[exit code: 0]

$ curldiff diff a.json b.json --ignore a
✔ no differences  (1 ms, 0 fields compared · 1 ignored)
[exit code: 0]

$ curldiff diff empty.json added.json
⚠ 1 difference  (1 ms, 1 field compared)
  ✚ added added: 1
  summary: 1 added · 0 removed · 0 value_changed · 0 type_changed · 0 ignored · 1 ms
[exit code: 1]

$ curldiff diff left.json right.json --ignore a,b
✔ no differences  (1 ms, 0 fields compared · 2 ignored)
[exit code: 0]

$ curldiff diff a.json overflow.json --json --color
✖ curldiff: unsupported non-finite number inf at added in overflow.json
Try: curldiff diff baseline.json current.json
[exit code: 2]

$ curldiff diff a.json nan.json --json
✖ curldiff: unsupported non-finite number NaN in nan.json
Try: curldiff diff baseline.json current.json
[exit code: 2]

$ curldiff replay -c "curl http://127.0.0.1:51860/api/nonfinite" --label nonfinite --json
✖ curldiff: unsupported non-finite number inf at added in response
Try: curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --label users
[exit code: 2]

$ curldiff parse -c "curl -H 'NoColon' 'http://host/'"
✖ curldiff: header must look like 'Name: value': 'NoColon'
Try: curldiff parse -c "curl 'http://localhost:3000/api/users/1'"
[exit code: 2]

$ curldiff 
curldiff 0.1.0 — replay a curl command and see exactly which JSON fields changed.

No login. No cloud. Zero collection setup.

Examples:
  curldiff parse -c "curl 'http://localhost:3000/api/users/1'"
  curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --label users
  curldiff serve
  curldiff diff baseline.json current.json

Run 'curldiff --help' for all commands and options.
Try: curldiff --help
[exit code: 2]

$ curldiff diff missing-baseline.json current.json
✖ curldiff: cannot read missing-baseline.json: [Errno 2] No such file or directory: 'missing-baseline.json'
Try: curldiff diff baseline.json current.json
[exit code: 2]

$ PYTHONUTF8=0 PYTHONIOENCODING=cp1252 curldiff parse -c "curl -H 'NoColon' 'http://host/'"
[x] curldiff: header must look like 'Name: value': 'NoColon'

Try: curldiff parse -c "curl 'http://localhost:3000/api/users/1'"

[exit code: 2]

$ curldiff serve --host 127.0.0.1 --port 51864
GET / -> 200 text/html; charset=utf-8

$ curl -s http://127.0.0.1:51864/api/replay -H 'Content-Type: text/plain' -d '{}'
{"status": 2, "error": "Content-Type must be application/json", "hint": "curl -X POST http://127.0.0.1:51864/api/replay -H 'Content-Type: application/json' -d '{\"curl\": \"curl http://localhost:3000/api/users/1\"}'"}
[http 415]

$ curl -s http://127.0.0.1:51864/api/replay -H 'Host: evil.example' -H 'Content-Type: application/json' -d '{}'
{"status": 2, "error": "forbidden host: curldiff serve only accepts loopback Host headers", "hint": "curldiff serve --host 127.0.0.1 --port 51864"}
[http 403]

$ curl -s http://127.0.0.1:51864/api/replay -H 'Origin: http://evil.example' -H 'Content-Type: application/json' -d '{}'
{"status": 2, "error": "forbidden origin: cross-origin requests are rejected to protect local baselines", "hint": "Open http://127.0.0.1:51864/ directly instead of calling the API cross-origin"}
[http 403]
```

### R5.3 — Full unit suite

Command:

```sh
python -m unittest discover -s tests -v
```

Exit code: `0`

```text
...
----------------------------------------------------------------------
Ran 94 tests in 34.726s

OK
```

(36 pre-existing tests + 16 in `tests/test_polish.py` + 13 in `tests/test_review_fixes.py` + 14 in `tests/test_ux_polish.py` + 15 in `tests/test_round4_fixes.py`.)

### R5.4 — Cleanup

Temporary venv and fixture state under `%TEMP%\curldiff-r5`, plus all loopback servers, were terminated/removed after capture.
