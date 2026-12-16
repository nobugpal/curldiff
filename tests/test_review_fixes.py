"""Regression tests for the polish review findings (fix round 2)."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from curldiff import cli
from tests.helpers import ROOT, TtyBuffer, run_cli


class TimeoutValidationTests(unittest.TestCase):
    """P1: non-finite and platform-overflowing timeouts must be friendly."""

    def test_non_finite_and_huge_timeouts_exit_two(self):
        values = ("inf", "-inf", "nan", "0", "-1", "1e20", "1e100", "1e308")
        with tempfile.TemporaryDirectory() as directory:
            for value in values:
                with self.subTest(timeout=value):
                    result = run_cli(
                        [
                            "replay",
                            "-c",
                            "curl 'http://127.0.0.1:1/'",
                            "--label",
                            "timeout",
                            "--timeout=%s" % value,
                        ],
                        cwd=directory,
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    lines = result.stderr.strip().splitlines()
                    self.assertEqual(len(lines), 2, result.stderr)
                    self.assertTrue(lines[0].startswith("✖ curldiff: "), result.stderr)
                    self.assertTrue(lines[1].startswith("Try: "), result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((Path(directory) / ".curldiff").exists())


class EscapeInjectionTests(unittest.TestCase):
    """P2a: control characters in JSON keys must not reach the terminal."""

    def _write_pair(self, directory):
        before = {"key\u001b[31m": 1, "line\nbreak": "old\u001b[0m"}
        after = {"key\u001b[31m": 2, "line\nbreak": "new"}
        first = Path(directory) / "before.json"
        second = Path(directory) / "after.json"
        first.write_text(json.dumps(before), encoding="utf-8")
        second.write_text(json.dumps(after), encoding="utf-8")
        return first, second

    def test_control_characters_in_keys_are_escaped_in_text_output(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory)
            for extra in (["--no-color"], []):
                with self.subTest(extra=extra):
                    env = {"NO_COLOR": "1"} if not extra else {"NO_COLOR": ""}
                    result = run_cli(["diff", str(first), str(second)] + extra, env=env)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertNotIn("\x1b", result.stdout)
                    self.assertIn("key\\x1b[31m", result.stdout)
                    self.assertIn("line\\nbreak", result.stdout)
                    lines = result.stdout.splitlines()
                    self.assertEqual(len(lines), 4, result.stdout)
                    self.assertIn("2 differences", lines[0])
                    self.assertIn("summary:", lines[-1])
                    self.assertIn("old\\u001b[0m", result.stdout)

            forced = run_cli(["diff", str(first), str(second), "--color"], env={"NO_COLOR": ""})
            self.assertEqual(forced.returncode, 1, forced.stderr)
            self.assertIn("key\\x1b[31m", forced.stdout)
            # Both entries are value_changed (yellow); the key's ESC was escaped.
            self.assertNotIn("\x1b[31m", forced.stdout)

    def test_json_output_preserves_control_character_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory)
            result = run_cli(["diff", str(first), str(second), "--json"])
            self.assertEqual(result.returncode, 1, result.stderr)
            entries = json.loads(result.stdout)
            self.assertEqual([entry["path"] for entry in entries], ["key\x1b[31m", "line\nbreak"])


class CurlValidationTests(unittest.TestCase):
    """P2b: malformed header names/methods are rejected before sending."""

    def test_invalid_header_names_are_rejected(self):
        cases = (
            "curl -H 'Bad Name: value' 'http://host/api/x'",
            "curl -H ': value' 'http://host/api/x'",
            "curl -H 'Bad\x1bName: value' 'http://host/api/x'",
            "curl -H 'X-Test: bad\x1b[31mvalue' 'http://host/api/x'",
        )
        for curl in cases:
            with self.subTest(curl=curl):
                result = run_cli(["parse", "-c", curl])
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertTrue(result.stderr.startswith("✖ curldiff: "), result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_invalid_methods_are_rejected(self):
        cases = (
            "curl -X 'BAD METHOD' 'http://host/api/x'",
            "curl -X 'GET\tPOST' 'http://host/api/x'",
            "curl -X 'GET\x1bPOST' 'http://host/api/x'",
            "curl -X '' 'http://host/api/x'",
        )
        for curl in cases:
            with self.subTest(curl=curl):
                result = run_cli(["parse", "-c", curl])
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertTrue(result.stderr.startswith("✖ curldiff: "), result.stderr)
                self.assertNotIn("Traceback", result.stderr)


class UnknownOptionUrlTests(unittest.TestCase):
    """P2c: an unknown option value must not overwrite the target URL."""

    def test_url_shaped_unknown_option_value_does_not_replace_target(self):
        curl = "curl http://host/ok --unknown https://example.test/value"
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("multiple URLs are not supported", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_second_positional_url_is_rejected_and_url_option_still_overrides(self):
        second = run_cli(["parse", "-c", "curl http://host/one http://host/two"])
        self.assertEqual(second.returncode, 2, second.stderr)
        self.assertIn("multiple URLs are not supported", second.stderr)

        explicit = run_cli(["parse", "-c", "curl http://host/one --url http://host/two"])
        self.assertEqual(explicit.returncode, 0, explicit.stderr)
        self.assertEqual(json.loads(explicit.stdout)["url"], "http://host/two")


class ColorSetupTests(unittest.TestCase):
    """Nit: forced color must still enable Windows VT; auto color obeys it."""

    def test_forced_color_runs_windows_vt_setup_on_a_tty(self):
        args = SimpleNamespace(no_color=False, color=True)
        with mock.patch.object(cli, "_enable_windows_ansi", return_value=True) as enable:
            with mock.patch.object(cli.sys, "platform", "win32"):
                self.assertTrue(cli._use_color(args, TtyBuffer()))
        enable.assert_called_once()

    def test_auto_color_disabled_when_windows_vt_setup_fails(self):
        args = SimpleNamespace(no_color=False, color=False)
        with mock.patch.object(cli, "_enable_windows_ansi", return_value=False):
            with mock.patch.object(cli.sys, "platform", "win32"):
                self.assertFalse(cli._use_color(args, TtyBuffer()))

    def test_forced_color_into_a_pipe_does_not_need_a_console(self):
        args = SimpleNamespace(no_color=False, color=True)
        self.assertTrue(cli._use_color(args, SimpleNamespace(isatty=lambda: False)))


class DocumentationContractTests(unittest.TestCase):
    """P2d + acceptance-report nit: docs match the shipped behavior."""

    def test_readme_scopes_json_flag_and_documents_error_and_color_rules(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("Every command accepts `--json`", readme)
        self.assertIn("`parse`, `replay`, and `diff` accept `--json`", readme)
        self.assertIn("mutually exclusive", readme)
        self.assertIn("overrides a non-empty `NO_COLOR`", readme)
        self.assertIn("argparse", readme)
        self.assertIn("usage:", readme)

    def test_design_review_records_actual_usage_diagnostic(self):
        review = (ROOT / "docs" / "DESIGN-REVIEW.md").read_text(encoding="utf-8")
        self.assertIn("usage:", review)
        self.assertIn("two-part", review)
        self.assertIn("serve", review)

    def test_acceptance_report_uses_pipefail_and_pins_tested_sha(self):
        report = (ROOT / "docs" / "AC-REPORT.md").read_text(encoding="utf-8")
        self.assertIn("set -o pipefail", report)
        self.assertRegex(report, r"Pinned SHA: `?[0-9a-f]{7,40}`?")
        self.assertIn("Round 3", report)


if __name__ == "__main__":
    unittest.main()
