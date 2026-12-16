# Design Review — pre-release polish round

Scope: audit of `curldiff` against its positioning — **No login. No cloud. Zero collection setup.** (paste a `curl`, replay it, structurally diff JSON against a baseline) — on branch `feature/polish` from `main` @ `d0293c6`.

Runtime constraint kept: Python 3.9+, standard library only; tests use stdlib `unittest`.

## Gaps found and fixed

| # | Area | Gap found | Fix |
| --- | --- | --- | --- |
| G1 | CLI UX | No `--version` flag; version only existed in `__init__.py` / `pyproject.toml`. | Added `--version` printing `curldiff 0.1.0` and exiting `0` (`curldiff/cli.py`). |
| G2 | CLI UX | `--json` existed only on `parse` (where JSON is already the default); `replay` and `diff` only accepted `--format json`, so scripts could not use one uniform flag. | Added `--json` to `parse`, `replay`, and `diff` as an alias for JSON output (`curldiff/cli.py`). `--format` still works. |
| G3 | CLI UX | Help text gave no descriptions for subcommands or examples pointer; unknown subcommand/flag relied on bare argparse output. | Added subcommand descriptions, an epilog pointing to `<command> --help`, and kept argparse's friendly one-line `curldiff: error: ...` with exit `2` (verified no traceback). |
| G4 | Output | No ANSI color support at all, despite the diff being the primary product surface. | Added semantic ANSI coloring in `text` mode (`curldiff/diff.py`): green = `added`, red = `removed`, yellow = `type_changed` / `value_changed`. Auto-enabled only when stdout is a TTY; `NO_COLOR` (non-empty) and `--no-color` disable it; `--color` forces it; JSON is never colored; Windows console VT processing is enabled when attached to a TTY (`curldiff/cli.py`). Output stays path-sorted and deterministic. |
| G5 | curl tolerance | `-A/--user-agent`, `-e/--referer`, and `-b/--cookie` were silently swallowed as value flags instead of producing request headers, so authenticated/identified requests replayed incorrectly. | Implemented header mapping: `-A` → `User-Agent`, `-e` → `Referer`, `-b/--cookie` → `Cookie` (repeated cookie options joined with `; `). Attached short forms (`-Afoo`, `-bsession=1`, `-m5`) supported (`curldiff/curl_parse.py`). |
| G6 | curl tolerance | `-L`, `-m/--max-time`, and `--connect-timeout` were tolerated but untested; unknown value flags needed a regression guard. | Kept `-L` as a boolean flag (redirects are followed by default by `urllib`); `-m/--max-time` and `--connect-timeout` are accepted and skipped (replay timeout is controlled by `--timeout`); unknown `--flag value` and `--flag=value` are skipped. Added tests for all of them. |
| G7 | Friendly errors | `urllib.request.Request(...)` was constructed outside the `try`, so an invalid URL/header/method raising `ValueError` could escape as a traceback. | Moved request construction inside the guarded block; all request failures now become one-line `curldiff: ...` errors with exit `2` (`curldiff/replay.py`). Verified non-JSON body, connection refused, and timeout. |
| G8 | Errors | Non-JSON response, refused connection, and timeout behavior was not covered by an explicit friendly-error test. | Added subprocess tests asserting exit `2`, a single stderr line starting `curldiff: `, and no traceback (`tests/test_polish.py`). |
| G9 | Serve UI | Single-page UI existed; needed confirmation that all controls described by the product (paste curl, ignore field, Replay, baseline save/overwrite, status/error, side-by-side diff) are present and work end-to-end. | Confirmed via unit tests and a black-box run of `curldiff serve` (GET `/` 200 HTML; POST `/api/replay` baseline save then diff). No UI behavior change was needed; loopback/CSRF/Host guards from fix round 1 remain in place. |
| G10 | Repo hygiene | `.gitignore` missed `.venv/` and `venv/`. | Added both (`.gitignore`). `LICENSE` is complete MIT; `pyproject.toml` installs cleanly in a fresh venv (verified in `docs/AC-REPORT.md`). |
| G11 | README accuracy | Quickstart claimed `pipx install curldiff`, implying a published package; `--json`/color/curl-flag behavior and the JSON schema/exit-code contract for agents were undocumented or stale. | Rewrote `README.md`: badges, pain-point comparison, Mermaid workflow, real ANSI 4-type diff output, 3-step quickstart using `pip install .`, full `For AI Agents` schema + exit-code contract + copy-paste regression loop, and updated curl/CLI reference. |
| G12 | Tests | No coverage for version/help/unknown args, `--json` aliases, colors, new curl headers, or friendly-error one-line format. | Added `tests/test_polish.py` (16 tests). Full suite: 52 tests, all passing (36 pre-existing + 16 new). |

## Deliberate limits (documented, not fixed)

- **Arrays align by index only.** Inserting/removing in the middle of an array shifts subsequent indices; LCS alignment remains future work.
- **`-m/--max-time` and `--connect-timeout` are tolerated, not applied.** Replay timeout is controlled by `curldiff replay --timeout S` (keeps one timeout knob and one request schema `{method, url, headers, body}`).
- **`-b/--cookie` treats its value as the `Cookie` header value.** Reading Netscape cookie-jar files is out of scope.
- **`serve` has no authentication by design.** It binds loopback only and rejects non-loopback `Host`, cross-origin `Origin`, and non-JSON `POST` bodies.

## Verification

- `python -m unittest discover -s tests -v` → 52 tests, `OK`, exit `0` (captured in `docs/AC-REPORT.md`).
- Black-box accept run in a fresh venv against a local stdlib HTTP server: captured in `docs/AC-REPORT.md` § "Round 2 — black-box acceptance".
