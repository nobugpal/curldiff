# Design Review — pre-release polish round

Scope: audit of `curldiff` against its positioning — **No login. No cloud. Zero collection setup.** (paste a `curl`, replay it, structurally diff JSON against a baseline) — on branch `feature/polish` from `main` @ `d0293c6`.

Runtime constraint kept: Python 3.9+, standard library only; tests use stdlib `unittest`.

## Gaps found and fixed

| # | Area | Gap found | Fix |
| --- | --- | --- | --- |
| G1 | CLI UX | No `--version` flag; version only existed in `__init__.py` / `pyproject.toml`. | Added `--version` printing `curldiff 0.1.0` and exiting `0` (`curldiff/cli.py`). |
| G2 | CLI UX | `--json` existed only on `parse` (where JSON is already the default); `replay` and `diff` only accepted `--format json`, so scripts could not use one uniform flag. | Added `--json` to `parse`, `replay`, and `diff` as an alias for JSON output (`curldiff/cli.py`). `--format` still works. |
| G3 | CLI UX | Help text gave no descriptions for subcommands or examples pointer; the actual diagnostic shape for usage errors was not documented. | Added subcommand descriptions and an epilog pointing to `<command> --help`. Argparse usage errors are two-part (a `usage:` block plus `curldiff: error: ...`) and exit `2`; runtime `CurldiffError`s are one-line `curldiff: ...` and exit `2` (verified no traceback). |
| G4 | Output | No ANSI color support at all, despite the diff being the primary product surface. | Added semantic ANSI coloring in `text` mode (`curldiff/diff.py`): green = `added`, red = `removed`, yellow = `type_changed` / `value_changed`. Auto-enabled only when stdout is a TTY; `NO_COLOR` (non-empty) and `--no-color` disable it; `--color` forces it; JSON is never colored; Windows console VT processing is enabled when attached to a TTY (`curldiff/cli.py`). Output stays path-sorted and deterministic. |
| G5 | curl tolerance | `-A/--user-agent`, `-e/--referer`, and `-b/--cookie` were silently swallowed as value flags instead of producing request headers, so authenticated/identified requests replayed incorrectly. | Implemented header mapping: `-A` → `User-Agent`, `-e` → `Referer`, `-b/--cookie` → `Cookie` (repeated cookie options joined with `; `). Attached short forms (`-Afoo`, `-bsession=1`, `-m5`) supported (`curldiff/curl_parse.py`). |
| G6 | curl tolerance | `-L`, `-m/--max-time`, and `--connect-timeout` were tolerated but untested; unknown value flags needed a regression guard. | Kept `-L` as a boolean flag (redirects are followed by default by `urllib`); `-m/--max-time` and `--connect-timeout` are accepted and skipped (replay timeout is controlled by `--timeout`); unknown `--flag value` and `--flag=value` are skipped. Added tests for all of them. |
| G7 | Friendly errors | `urllib.request.Request(...)` was constructed outside the `try`, so an invalid URL/header/method raising `ValueError` could escape as a traceback. | Moved request construction inside the guarded block; all request failures now become one-line `curldiff: ...` errors with exit `2` (`curldiff/replay.py`). Verified non-JSON body, connection refused, and timeout. |
| G8 | Errors | Non-JSON response, refused connection, and timeout behavior was not covered by an explicit friendly-error test. | Added subprocess tests asserting exit `2`, a single stderr line starting `curldiff: `, and no traceback (`tests/test_polish.py`). |
| G9 | Serve UI | Single-page UI existed; needed confirmation that all controls described by the product (paste curl, ignore field, Replay, baseline save/overwrite, status/error, side-by-side diff) are present and work end-to-end. | Confirmed via unit tests and a black-box run of `curldiff serve` (GET `/` 200 HTML; POST `/api/replay` baseline save then diff). No UI behavior change was needed; loopback/CSRF/Host guards from fix round 1 remain in place. |
| G10 | Repo hygiene | `.gitignore` missed `.venv/` and `venv/`. | Added both (`.gitignore`). `LICENSE` is complete MIT; `pyproject.toml` installs cleanly in a fresh venv (verified in `docs/AC-REPORT.md`). |
| G11 | README accuracy | Quickstart claimed `pipx install curldiff`, implying a published package; `--json`/color/curl-flag behavior and the JSON schema/exit-code contract for agents were undocumented or stale. | Rewrote `README.md`: badges, pain-point comparison, Mermaid workflow, real ANSI 4-type diff output, 3-step quickstart using `pip install .`, full `For AI Agents` schema + exit-code contract + copy-paste regression loop, and updated curl/CLI reference. |
| G12 | Tests | No coverage for version/help/unknown args, `--json` aliases, colors, new curl headers, or friendly-error one-line format. | Added `tests/test_polish.py` (16 tests). |

## Fix round 2 — independent review findings

Reviewed SHA: `4351717aa9ed203ce300a766e216bd6d5bb1c87d`. All findings below are fixed on `feature/polish`; each has a regression test in `tests/test_review_fixes.py` that fails on the reviewed SHA (verified against a `git archive` of that SHA) and passes after the fix.

| Finding | Severity | Gap | Fix | Regression test |
| --- | --- | --- | --- | --- |
| P1 | HIGH | `--timeout inf` / huge finite values raised `OverflowError` and exited `1` with a traceback instead of a friendly exit `2`. | `replay._validate_timeout`: rejects non-finite and non-positive values, probes the platform socket limit, and wraps overflow/OS errors as `CurldiffError`; `_fetch_json` also catches `OverflowError`. | `tests.test_review_fixes.TimeoutValidationTests.test_non_finite_and_huge_timeouts_exit_two` |
| P2a | MEDIUM | JSON keys with control characters emitted raw ESC in text output, bypassing `--no-color` / `NO_COLOR`. | `diff._escape_text` escapes non-printable characters in rendered paths (`\x1b`, `\n`, …) before semantic colors are applied; values were already JSON-escaped; `--json` remains valid JSON with raw path data. | `tests.test_review_fixes.EscapeInjectionTests.test_control_characters_in_keys_are_escaped_in_text_output`, `test_json_output_preserves_control_character_paths` |
| P2b | MEDIUM | Malformed header names (space/control chars) were silently dropped; invalid methods reached the server. | RFC 7230 token validation for header names and methods, plus rejection of control characters in header values (`-H`, `-A`, `-e`, `-b`), all as `CurldiffError` exit `2` before sending. | `tests.test_review_fixes.CurlValidationTests.test_invalid_header_names_are_rejected`, `test_invalid_methods_are_rejected` |
| P2c | MEDIUM | A URL-shaped unknown-option value could replace the real target URL. | Unknown flags never swallow URL-shaped tokens; a second positional URL is rejected as ambiguous (`multiple URLs are not supported`, exit `2`) instead of overriding the first. `--url` still overrides explicitly. Heuristic limit documented in README. | `tests.test_review_fixes.UnknownOptionUrlTests.test_url_shaped_unknown_option_value_does_not_replace_target`, `test_second_positional_url_is_rejected_and_url_option_still_overrides` |
| P2d | MEDIUM | README/DESIGN-REVIEW overstated the error contract (single-line) and `--json` scope (`serve` does not accept it). | README now separates argparse usage errors (two-part) from runtime one-line errors, and scopes `--json` to `parse`/`replay`/`diff`; this document's G3 is corrected. | `tests.test_review_fixes.DocumentationContractTests.test_readme_scopes_json_flag_and_documents_error_and_color_rules`, `test_design_review_records_actual_usage_diagnostic` |
| Nit | LOW | Forced `--color` skipped Windows VT setup; auto-color ignored a failed VT switch. | `_use_color` runs VT setup on the forced TTY path too, and auto-color returns plain text when a native console cannot be switched to VT. Piped forced color still emits ANSI. | `tests.test_review_fixes.ColorSetupTests.test_forced_color_runs_windows_vt_setup_on_a_tty`, `test_auto_color_disabled_when_windows_vt_setup_fails`, `test_forced_color_into_a_pipe_does_not_need_a_console` |
| Nit | LOW | README did not spell out `NO_COLOR` precedence, piped default, or mutual exclusion. | Documented that `--color` overrides non-empty `NO_COLOR`, piped output is plain unless forced, and the two flags are mutually exclusive. | `tests.test_review_fixes.DocumentationContractTests.test_readme_scopes_json_flag_and_documents_error_and_color_rules` |
| Nit | LOW | Acceptance transcript showed `... --color | cat -v` with an `[exit code: 1]` that a shell pipeline would not prove. | Round 3 transcript uses `set -o pipefail` and an explicit status capture; each acceptance round is pinned to its tested SHA. | `tests.test_review_fixes.DocumentationContractTests.test_acceptance_report_uses_pipefail_and_pins_tested_sha` |

## Deliberate limits (documented, not fixed)

- **Arrays align by index only.** Inserting/removing in the middle of an array shifts subsequent indices; LCS alignment remains future work.
- **Unknown curl options use a conservative heuristic.** An unknown flag followed by a non-URL token is assumed to take it as a value; URL-shaped tokens are never swallowed. A second positional URL is rejected as ambiguous (exit `2`) rather than guessed; `--url` remains the explicit override.
- **`-m/--max-time` and `--connect-timeout` are tolerated, not applied.** Replay timeout is controlled by `curldiff replay --timeout S` (keeps one timeout knob and one request schema `{method, url, headers, body}`). The timeout must be finite and within the platform socket limit; larger values are rejected with exit `2` rather than crashing.
- **`-b/--cookie` treats its value as the `Cookie` header value.** Reading Netscape cookie-jar files is out of scope.
- **`serve` has no authentication by design.** It binds loopback only and rejects non-loopback `Host`, cross-origin `Origin`, and non-JSON `POST` bodies.

## Verification

- `python -m unittest discover -s tests -v` → 65 tests, `OK`, exit `0` (36 pre-existing + 16 in `tests/test_polish.py` + 13 in `tests/test_review_fixes.py`; captured in `docs/AC-REPORT.md`).
- Black-box accept runs in a fresh venv against a local stdlib HTTP server: captured in `docs/AC-REPORT.md` § "Round 2 — black-box acceptance" (pinned to `4351717`) and § "Round 3 — fix round 2 (codex review findings)" (pinned to `b5f5fa6`).
- Regression suite was also run against a `git archive` of `4351717`: 17 subtest failures across 8 tests in `tests/test_review_fixes.py`, confirming the new tests detect the reviewed defects.

## Open gaps

None known at the pinned SHA. The heuristic/limits above are documented behavior, not defects.
