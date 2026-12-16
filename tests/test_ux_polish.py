"""UX polish round: terminal visuals, friendly guidance, and dashboard markers."""

import http.client
import json
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from curldiff import serve
from tests.helpers import ROOT, FixtureServer, cli_env, run_cli

UNICODE_ICONS = ("✔", "⚠", "✖", "✚")


class SummaryOutputTests(unittest.TestCase):
    def _write_pair(self, directory, before, after):
        first = Path(directory) / "before.json"
        second = Path(directory) / "after.json"
        first.write_text(json.dumps(before), encoding="utf-8")
        second.write_text(json.dumps(after), encoding="utf-8")
        return first, second

    def test_baseline_saved_line_has_icon_stats_and_fields(self):
        with FixtureServer({"ok": True, "count": 1, "name": "x", "role": "admin"}) as server:
            with tempfile.TemporaryDirectory() as directory:
                curl = "curl '%s/api/users/1'" % server.url
                result = run_cli(["replay", "-c", curl, "--label", "users"], cwd=directory)
        self.assertEqual(result.returncode, 0, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertEqual(len(lines), 1, result.stdout)
        self.assertRegex(
            lines[0],
            r"^✔ baseline saved  GET http://127\.0\.0\.1:\d+/api/users/1  \(\d+ ms, 4 fields\)$",
        )
        self.assertNotIn("\x1b", result.stdout)

    def test_diff_report_rows_summary_panel_and_ignored_counts(self):
        baseline = {
            "keep": "same",
            "secret": "s",
            "value": 1,
            "typed": 1,
            "removed": "x",
        }
        with FixtureServer(baseline) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl '%s/api/data'" % server.url
            saved = run_cli(["replay", "-c", curl, "--label", "report"], cwd=directory)
            self.assertEqual(saved.returncode, 0, saved.stderr)

            server.payload = {
                "keep": "same",
                "secret": "changed-but-ignored",
                "value": 2,
                "typed": "1",
                "added": "y",
            }
            changed = run_cli(
                ["replay", "-c", curl, "--label", "report", "--ignore", "secret"],
                cwd=directory,
            )
            self.assertEqual(changed.returncode, 1, changed.stderr)
            lines = changed.stdout.strip().splitlines()
            self.assertEqual(len(lines), 6, changed.stdout)
            self.assertRegex(
                lines[0],
                r"^⚠ 4 differences  \(\d+ ms, 5 fields compared · 1 ignored\)$",
            )
            self.assertTrue(lines[1].startswith('  ✚ added added: "y"'), lines[1])
            self.assertTrue(lines[2].startswith('  ✖ removed removed: "x"'), lines[2])
            self.assertTrue(
                lines[3].startswith("  ! type_changed typed: number -> string"), lines[3]
            )
            self.assertTrue(
                lines[4].startswith("  ~ value_changed value: 1 -> 2"), lines[4]
            )
            self.assertRegex(
                lines[5],
                r"^  summary: 1 added · 1 removed · 1 value_changed · 1 type_changed · 1 ignored · \d+ ms$",
            )

            server.payload = dict(baseline)
            quiet = run_cli(
                ["replay", "-c", curl, "--label", "report", "--ignore", "secret"],
                cwd=directory,
            )
            self.assertEqual(quiet.returncode, 0, quiet.stderr)
            self.assertRegex(
                quiet.stdout.strip(),
                r"^✔ no differences  \(\d+ ms, 4 fields compared · 1 ignored\)$",
            )

            plain = run_cli(["replay", "-c", curl, "--label", "report"], cwd=directory)
            self.assertEqual(plain.returncode, 0, plain.stderr)
            self.assertRegex(
                plain.stdout.strip(),
                r"^✔ no differences  \(\d+ ms, 5 fields compared\)$",
            )

    def test_diff_command_reports_summary_and_icons(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(
                directory,
                {"added": 1, "removed": 2, "typed": 1, "value": "a"},
                {"removed": 2, "typed": "1", "value": "b", "extra": 3},
            )
            result = run_cli(["diff", str(first), str(second), "--ignore", "extra"])
        self.assertEqual(result.returncode, 1, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertRegex(
            lines[0], r"^⚠ 3 differences  \(\d+ ms, 4 fields compared · 1 ignored\)$"
        )
        self.assertTrue(lines[1].startswith("  ✖ removed added: 1"), lines[1])
        self.assertTrue(
            lines[2].startswith("  ! type_changed typed: number -> string"), lines[2]
        )
        self.assertTrue(
            lines[3].startswith('  ~ value_changed value: "a" -> "b"'), lines[3]
        )
        self.assertRegex(
            lines[4],
            r"^  summary: 0 added · 1 removed · 1 value_changed · 1 type_changed · 1 ignored · \d+ ms$",
        )

    def test_parse_text_summary_and_default_json(self):
        curl = (
            "curl -X POST -H 'Content-Type: application/json' -H 'X-A: b' "
            "-d '{\"a\": 1}' 'http://localhost:3000/api/x'"
        )
        text = run_cli(["parse", "-c", curl, "--format", "text"])
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertRegex(
            text.stdout.strip(),
            r"^✔ parsed POST http://localhost:3000/api/x  \(2 headers, 8-byte body, \d+ ms\)$",
        )

        default = run_cli(["parse", "-c", curl])
        self.assertEqual(default.returncode, 0, default.stderr)
        self.assertEqual(json.loads(default.stdout)["method"], "POST")
        self.assertNotIn("✔", default.stdout)
        self.assertNotIn("summary:", default.stdout)


class EncodingFallbackTests(unittest.TestCase):
    def _assert_ascii_markers(self, result, expected):
        self.assertNotIn("\x1b", result.stdout)
        for icon in UNICODE_ICONS:
            self.assertNotIn(icon, result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        self.assertIn(expected, result.stdout)

    def test_non_utf8_stdout_falls_back_to_ascii_markers(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "before.json"
            second = Path(directory) / "after.json"
            first.write_text(json.dumps({"value": 1, "café": "old"}), encoding="utf-8")
            second.write_text(json.dumps({"value": 2, "café": "new"}), encoding="utf-8")

            for encoding in ("cp1252", "ascii"):
                with self.subTest(encoding=encoding):
                    code, stdout, stderr = self._run_raw(
                        ["diff", str(first), str(second)], encoding
                    )
                    changed = subprocess.CompletedProcess([], code, stdout, stderr)
                    self.assertEqual(changed.returncode, 1, changed.stderr)
                    self._assert_ascii_markers(changed, "[!] 2 differences")
                    self.assertIn("~ value_changed", changed.stdout)
                    self.assertIn(" | ", changed.stdout)
                    if encoding == "cp1252":
                        self.assertIn("café", changed.stdout)
                    else:
                        # Non-ASCII field names are escaped instead of crashing.
                        self.assertIn("caf\\xe9", changed.stdout)

                    code, stdout, stderr = self._run_raw(
                        ["diff", str(first), str(first)], encoding
                    )
                    same = subprocess.CompletedProcess([], code, stdout, stderr)
                    self.assertEqual(same.returncode, 0, same.stderr)
                    self._assert_ascii_markers(same, "[OK] no differences")

    def _run_raw(self, args, encoding):
        env = cli_env()
        env.update({"PYTHONUTF8": "0", "PYTHONIOENCODING": encoding})
        proc = subprocess.run(
            [sys.executable, "-m", "curldiff"] + list(args),
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            timeout=30,
        )
        return (
            proc.returncode,
            proc.stdout.decode(encoding),
            proc.stderr.decode(encoding),
        )


class JsonPurityTests(unittest.TestCase):
    def test_json_modes_never_contain_icons_ansi_or_summary(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "a.json"
            second = Path(directory) / "b.json"
            first.write_text(json.dumps({"value": 1}), encoding="utf-8")
            second.write_text(json.dumps({"value": 2}), encoding="utf-8")

            for args in (
                ["diff", str(first), str(second), "--json", "--color"],
                ["diff", str(first), str(second), "--format", "json", "--color"],
            ):
                with self.subTest(args=args):
                    result = run_cli(args)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertNotIn("\x1b", result.stdout)
                    self.assertNotIn("summary:", result.stdout)
                    for icon in UNICODE_ICONS:
                        self.assertNotIn(icon, result.stdout)
                    self.assertEqual(
                        json.loads(result.stdout),
                        [{"type": "value_changed", "path": "value", "from": 1, "to": 2}],
                    )

            parse_json = run_cli(["parse", "-c", "curl http://host/x", "--json", "--color"])
            self.assertEqual(parse_json.returncode, 0, parse_json.stderr)
            self.assertEqual(json.loads(parse_json.stdout)["url"], "http://host/x")
            self.assertNotIn("✔", parse_json.stdout)

            parse_format = run_cli(
                ["parse", "-c", "curl http://host/x", "--format", "json", "--color"]
            )
            self.assertEqual(parse_format.returncode, 0, parse_format.stderr)
            self.assertEqual(json.loads(parse_format.stdout)["url"], "http://host/x")
            self.assertNotIn("✔", parse_format.stdout)

        with FixtureServer({"ok": True}) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl '%s/api/data'" % server.url
            for args in (
                ["replay", "-c", curl, "--label", "pure", "--json", "--color"],
                ["replay", "-c", curl, "--label", "pure", "--format", "json", "--color"],
            ):
                with self.subTest(args=args):
                    result = run_cli(args, cwd=directory)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertNotIn("\x1b", result.stdout)
                    self.assertNotIn("summary:", result.stdout)
                    for icon in UNICODE_ICONS:
                        self.assertNotIn(icon, result.stdout)
                    payload = json.loads(result.stdout)
                    self.assertEqual(payload["status"], 0)


class GuidanceTests(unittest.TestCase):
    def test_no_arguments_prints_friendly_intro_and_examples(self):
        result = run_cli([])
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("curldiff", result.stderr)
        self.assertNotIn("usage:", result.stderr.lower())
        self.assertIn("curldiff parse -c", result.stderr)
        self.assertIn("curldiff replay -c", result.stderr)
        self.assertIn("curldiff serve", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_argparse_errors_include_example_command(self):
        bad_flag = run_cli(["replay", "-c", "curl http://host/x", "--bogus"])
        self.assertEqual(bad_flag.returncode, 2)
        self.assertIn("curldiff: error:", bad_flag.stderr)
        self.assertIn("Try: curldiff replay -c", bad_flag.stderr)
        self.assertNotIn("usage:", bad_flag.stderr.lower())
        self.assertNotIn("Traceback", bad_flag.stderr)

        missing = run_cli(["parse"])
        self.assertEqual(missing.returncode, 2)
        self.assertIn("curldiff: error:", missing.stderr)
        self.assertIn("Try: curldiff parse -c", missing.stderr)
        self.assertNotIn("Traceback", missing.stderr)

    def test_unparseable_curl_points_to_a_runnable_parse(self):
        result = run_cli(["parse", "-c", "curl"])
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertTrue(lines[0].startswith("✖ curldiff: "), result.stderr)
        self.assertTrue(lines[1].startswith("Try: curldiff parse -c "), result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_missing_and_invalid_json_files_give_runnable_fix(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = run_cli(["diff", str(Path(directory) / "nope.json"), "other.json"])
            self.assertEqual(missing.returncode, 2)
            self.assertIn("cannot read", missing.stderr)
            self.assertIn("curldiff diff baseline.json current.json", missing.stderr)
            self.assertIn("Try: ", missing.stderr)
            self.assertNotIn("Traceback", missing.stderr)

            bad = Path(directory) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            good = Path(directory) / "good.json"
            good.write_text("{}", encoding="utf-8")
            invalid = run_cli(["diff", str(bad), str(good)])
            self.assertEqual(invalid.returncode, 2)
            self.assertIn("invalid JSON", invalid.stderr)
            self.assertIn("curldiff diff baseline.json current.json", invalid.stderr)
            self.assertIn("Try: ", invalid.stderr)
            self.assertNotIn("Traceback", invalid.stderr)

    def test_non_json_response_and_timeout_include_next_steps(self):
        with FixtureServer(raw_body=b"<html>nope</html>") as server:
            with tempfile.TemporaryDirectory() as directory:
                result = run_cli(
                    ["replay", "-c", "curl '%s/api/data'" % server.url, "--label", "html"],
                    cwd=directory,
                )
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertTrue(lines[1].startswith("Try: curldiff replay -c "), lines[1])
        self.assertNotIn("Traceback", result.stderr)

    def test_serve_rejects_non_loopback_and_bad_port_with_safe_invocation(self):
        host = run_cli(["serve", "--host", "0.0.0.0"])
        self.assertEqual(host.returncode, 2)
        self.assertIn("loopback", host.stderr)
        self.assertIn("Try: curldiff serve --host 127.0.0.1", host.stderr)
        self.assertNotIn("Traceback", host.stderr)

        port = run_cli(["serve", "--port", "70000"])
        self.assertEqual(port.returncode, 2)
        self.assertIn("Try: curldiff serve --host 127.0.0.1", port.stderr)
        self.assertNotIn("Traceback", port.stderr)


class ServeDashboardTests(unittest.TestCase):
    def test_page_contains_empty_loading_summary_and_responsive_markers(self):
        html = serve.PAGE_HTML
        for marker in (
            "Paste a curl command and press Replay",
            "empty-state",
            "Replaying…",
            "aria-busy",
            "data-state",
            'id="status"',
            "role=\"status\"",
            'id="summary"',
            "count-added",
            "count-removed",
            "count-changed",
            "count-type_changed",
            "type_changed",
            "Ctrl+Enter",
            ".banner.error",
            ".banner.success",
            ".banner.loading",
            "@media",
            "grid-template-columns: 1fr 1fr",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, html)
        self.assertIn("setBusy(true)", html)
        self.assertIn('setStatus("loading"', html)
        self.assertIn('setStatus("error"', html)
        self.assertIn('setStatus("success"', html)
        self.assertIn("replayButton.disabled = loading", html)

    def _raw_request(self, port, method, path, headers, body=None):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            raw = response.read().decode("utf-8")
            return response.status, response.getheader("Content-Type", ""), raw
        finally:
            connection.close()

    def test_security_rejections_explain_why_and_show_safe_invocation(self):
        server = serve._Server(("127.0.0.1", 0), serve.Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            payload = b'{"curl": "curl http://localhost:3000/api/users/1"}'
            status, _, raw = self._raw_request(
                port,
                "POST",
                "/api/replay",
                {"Host": "evil.example", "Content-Type": "application/json"},
                payload,
            )
            self.assertEqual(status, 403, raw)
            body = json.loads(raw)
            self.assertEqual(body["status"], 2)
            self.assertIn("loopback", body["error"])
            self.assertIn("curldiff serve --host 127.0.0.1", body["hint"])

            host = "127.0.0.1:%d" % port
            status, _, raw = self._raw_request(
                port,
                "POST",
                "/api/replay",
                {"Host": host, "Content-Type": "text/plain"},
                payload,
            )
            self.assertEqual(status, 415, raw)
            body = json.loads(raw)
            self.assertIn("application/json", body["error"])
            self.assertIn("/api/replay", body["hint"])

            status, _, raw = self._raw_request(
                port,
                "POST",
                "/api/replay",
                {
                    "Host": host,
                    "Content-Type": "application/json",
                    "Origin": "http://evil.example",
                },
                payload,
            )
            self.assertEqual(status, 403, raw)
            body = json.loads(raw)
            self.assertIn("cross-origin", body["error"])
            self.assertIn("http://", body["hint"])

            status, content_type, raw = self._raw_request(
                port, "GET", "/", {"Host": host}
            )
            self.assertEqual(status, 200, raw)
            self.assertIn("text/html", content_type)
            self.assertIn("Paste a curl command and press Replay", raw)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
