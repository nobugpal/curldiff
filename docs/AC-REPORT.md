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
