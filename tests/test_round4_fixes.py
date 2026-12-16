"""Regression tests for the round 4 polish review findings."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from curldiff import serve
from curldiff.diff import render_diff
from curldiff.errors import CurldiffError
from curldiff.replay import replay_request
from tests.helpers import FixtureServer, ROOT, run_cli

DEEP_JSON = "[" * 600 + "0" + "]" * 600


def _write(path, value):
    if isinstance(value, str):
        text = value
    else:
        text = json.dumps(value)
    path.write_text(text, encoding="utf-8")
    return path


class DeepNestingTests(unittest.TestCase):
    """P1: 600-level JSON must not exhaust the recursion limit."""

    def test_baseline_save_json_and_text_handle_600_levels(self):
        with FixtureServer(raw_body=DEEP_JSON.encode("utf-8")) as server:
            curl = "curl '%s/api/deep'" % server.url
            with tempfile.TemporaryDirectory() as directory:
                json_result = run_cli(
                    ["replay", "-c", curl, "--label", "deep", "--json"],
                    cwd=directory,
                )
                self.assertEqual(json_result.returncode, 0, json_result.stderr)
                self.assertEqual(json_result.stderr, "")
                payload = json.loads(json_result.stdout)
                self.assertTrue(payload["baseline_saved"])
                self.assertNotIn("Traceback", json_result.stderr)

                again = run_cli(
                    ["replay", "-c", curl, "--label", "deep", "--json"],
                    cwd=directory,
                )
                self.assertEqual(again.returncode, 0, again.stderr)
                self.assertEqual(json.loads(again.stdout)["diff"], [])

            with tempfile.TemporaryDirectory() as directory:
                text_result = run_cli(
                    ["replay", "-c", curl, "--label", "deep"],
                    cwd=directory,
                )
                self.assertEqual(text_result.returncode, 0, text_result.stderr)
                lines = text_result.stdout.strip().splitlines()
                self.assertEqual(len(lines), 1, text_result.stdout)
                self.assertRegex(
                    lines[0], r"^✔ baseline saved  GET \S+  \(\d+ ms, 1 field\)$"
                )

    def test_diff_files_and_json_output_handle_600_levels(self):
        with tempfile.TemporaryDirectory() as directory:
            before = _write(Path(directory) / "before.json", DEEP_JSON)
            same = _write(Path(directory) / "same.json", DEEP_JSON)
            changed = _write(
                Path(directory) / "changed.json",
                "[" * 600 + "1" + "]" * 600,
            )

            equal = run_cli(["diff", str(before), str(same), "--json"])
            self.assertEqual(equal.returncode, 0, equal.stderr)
            self.assertEqual(json.loads(equal.stdout), [])

            different = run_cli(["diff", str(before), str(changed), "--json"])
            self.assertEqual(different.returncode, 1, different.stderr)
            entries = json.loads(different.stdout)
            self.assertEqual(len(entries), 1, entries)
            self.assertEqual(entries[0]["path"], "[0]" * 600)
            self.assertEqual(entries[0]["type"], "value_changed")

            text = run_cli(["diff", str(before), str(changed)])
            self.assertEqual(text.returncode, 1, text.stderr)
            self.assertIn("value_changed", text.stdout)
            self.assertNotIn("Traceback", text.stderr)

    def test_serve_api_baseline_save_handles_600_levels(self):
        with tempfile.TemporaryDirectory() as directory:
            with FixtureServer(raw_body=DEEP_JSON.encode("utf-8")) as fixture:
                curl = "curl '%s/api/deep'" % fixture.url

                def replay_with_tempdir(curl_command, ignore="", save=False):
                    return replay_request(
                        curl_command,
                        ignore=ignore,
                        save=save,
                        baseline_dir=directory,
                    )

                server = serve._Server(("127.0.0.1", 0), serve.Handler)
                port = server.server_address[1]
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    with mock.patch.object(serve, "replay_request", replay_with_tempdir):
                        status, raw = self._post(port, {"curl": curl})
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=5)

        self.assertEqual(status, 200, raw)
        payload = json.loads(raw)
        self.assertEqual(payload["status"], 0, payload)
        self.assertTrue(payload["baseline_saved"])

    def _post(self, port, payload):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            connection.request(
                "POST",
                "/api/replay",
                body=json.dumps(payload).encode("utf-8"),
                headers={
                    "Host": "127.0.0.1:%d" % port,
                    "Content-Type": "application/json",
                },
            )
            response = connection.getresponse()
            return response.status, response.read().decode("utf-8")
        finally:
            connection.close()


class CounterAccuracyTests(unittest.TestCase):
    """P2: fields compared and ignored must describe the filtered comparison."""

    def _pair(self, directory, before, after):
        return (
            _write(Path(directory) / "before.json", before),
            _write(Path(directory) / "after.json", after),
        )

    def test_ignored_only_comparison_reports_zero_fields_compared(self):
        with tempfile.TemporaryDirectory() as directory:
            before, after = self._pair(directory, {"a": 1}, {"a": 2})
            result = run_cli(
                ["diff", str(before), str(after), "--ignore", "a"]
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(
            result.stdout.strip(),
            r"^✔ no differences  \(\d+ ms, 0 fields compared · 1 ignored\)$",
        )

    def test_added_only_comparison_counts_the_comparison_leaf(self):
        with tempfile.TemporaryDirectory() as directory:
            before, after = self._pair(directory, {}, {"added": 1})
            result = run_cli(["diff", str(before), str(after)])
        self.assertEqual(result.returncode, 1, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertRegex(
            lines[0], r"^⚠ 1 difference  \(\d+ ms, 1 field compared\)$"
        )
        self.assertIn("1 added", lines[-1])

    def test_distinct_ignored_paths_on_opposite_sides_are_unioned(self):
        with tempfile.TemporaryDirectory() as directory:
            before, after = self._pair(directory, {"a": 1}, {"b": 2})
            result = run_cli(
                ["diff", str(before), str(after), "--ignore", "a,b"]
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(
            result.stdout.strip(),
            r"^✔ no differences  \(\d+ ms, 0 fields compared · 2 ignored\)$",
        )

    def test_replay_reports_filtered_fields_compared(self):
        with FixtureServer({"keep": 1, "secret": 2}) as server:
            curl = "curl '%s/api/data'" % server.url
            with tempfile.TemporaryDirectory() as directory:
                saved = run_cli(
                    ["replay", "-c", curl, "--label", "counts"], cwd=directory
                )
                self.assertEqual(saved.returncode, 0, saved.stderr)
                self.assertIn("2 fields)", saved.stdout)

                server.payload = {"keep": 1, "secret": 999}
                ignored = run_cli(
                    [
                        "replay",
                        "-c",
                        curl,
                        "--label",
                        "counts",
                        "--ignore",
                        "secret",
                    ],
                    cwd=directory,
                )
        self.assertEqual(ignored.returncode, 0, ignored.stderr)
        self.assertRegex(
            ignored.stdout.strip(),
            r"^✔ no differences  \(\d+ ms, 1 field compared · 1 ignored\)$",
        )


class NonFiniteJsonTests(unittest.TestCase):
    """P2: non-finite numbers must never leak into JSON output."""

    def test_overflow_and_nan_literals_in_files_exit_two(self):
        with tempfile.TemporaryDirectory() as directory:
            baseline = _write(Path(directory) / "a.json", {})
            for name, text in (
                ("overflow.json", '{"added": 1e400}'),
                ("nan.json", '{"added": NaN}'),
                ("infinity.json", '{"added": Infinity}'),
                ("neg_infinity.json", '{"added": -Infinity}'),
            ):
                with self.subTest(case=name):
                    bad = _write(Path(directory) / name, text)
                    result = run_cli(
                        ["diff", str(baseline), str(bad), "--json", "--color"]
                    )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertEqual(result.stdout, "")
                    lines = result.stderr.strip().splitlines()
                    self.assertEqual(len(lines), 2, result.stderr)
                    self.assertTrue(
                        lines[0].startswith("✖ curldiff: unsupported non-finite number"),
                        result.stderr,
                    )
                    self.assertTrue(lines[1].startswith("Try: "), result.stderr)
                    self.assertNotIn("Infinity", result.stdout)
                    self.assertNotIn("Traceback", result.stderr)

    def test_non_finite_response_and_baseline_exit_two_before_saving(self):
        with tempfile.TemporaryDirectory() as directory:
            for raw in (b'{"added": 1e400}', b'{"added": NaN}', b'{"added": Infinity}'):
                with self.subTest(raw=raw):
                    with FixtureServer(raw_body=raw) as server:
                        result = run_cli(
                            [
                                "replay",
                                "-c",
                                "curl '%s/api/data'" % server.url,
                                "--label",
                                "nonfinite",
                                "--json",
                            ],
                            cwd=directory,
                        )
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn("unsupported non-finite number", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse(
                        (Path(directory) / ".curldiff" / "baselines" / "nonfinite.json").exists()
                    )

            baselines = Path(directory) / ".curldiff" / "baselines"
            baselines.mkdir(parents=True)
            _write(baselines / "legacy.json", '{"body": {"x": NaN}}')
            with FixtureServer({"x": 1}) as server:
                result = run_cli(
                    [
                        "replay",
                        "-c",
                        "curl '%s/api/data'" % server.url,
                        "--label",
                        "legacy",
                        "--json",
                    ],
                    cwd=directory,
                )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("unsupported non-finite number", result.stderr)

    def test_json_renderer_refuses_non_finite_values(self):
        entries = [{"type": "added", "path": "x", "value": float("inf")}]
        with self.assertRaises(CurldiffError) as caught:
            render_diff(entries, "json", color=False)
        self.assertIn("unsupported non-finite number", str(caught.exception))


class DynamicServeHintTests(unittest.TestCase):
    """P2: API hints must use the actual bound port and bracket IPv6."""

    def _raw_post(self, port, headers, payload=b"{}"):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request("POST", "/api/replay", body=payload, headers=headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read().decode("utf-8"))
        finally:
            connection.close()

    def test_content_type_hint_uses_the_actual_port(self):
        server = serve._Server(("127.0.0.1", 0), serve.Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            host = "127.0.0.1:%d" % port
            status, body = self._raw_post(
                port,
                {"Host": host, "Content-Type": "text/plain"},
            )
            self.assertEqual(status, 415, body)
            self.assertIn("http://127.0.0.1:%d/api/replay" % port, body["hint"])

            status, body = self._raw_post(
                port,
                {"Host": "evil.example", "Content-Type": "application/json"},
            )
            self.assertEqual(status, 403, body)
            self.assertIn("--port %d" % port, body["hint"])

            status, body = self._raw_post(
                port,
                {
                    "Host": host,
                    "Content-Type": "application/json",
                    "Origin": "http://evil.example",
                },
            )
            self.assertEqual(status, 403, body)
            self.assertIn("http://127.0.0.1:%d/" % port, body["hint"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

    def test_ipv6_hints_are_bracketed(self):
        self.assertEqual(serve._display_host("::1"), "[::1]")
        self.assertEqual(
            serve._serve_command("::1", 54123),
            "curldiff serve --host [::1] --port 54123",
        )
        fake = type("FakeServer", (), {"server_address": ("::1", 54123)})()
        self.assertIn("http://[::1]:54123/api/replay", serve._api_hint(fake))


class GuidancePolishTests(unittest.TestCase):
    """Nits: error markers, runnable Try lines, no-args, and doc accuracy."""

    def test_errors_carry_icon_and_try_line_and_ascii_fallback(self):
        bad = run_cli(["parse", "-c", "curl -H 'NoColon' 'http://host/'"])
        self.assertEqual(bad.returncode, 2)
        lines = bad.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, bad.stderr)
        self.assertTrue(lines[0].startswith("✖ curldiff: "), bad.stderr)
        self.assertTrue(lines[1].startswith("Try: curldiff parse -c "), bad.stderr)

        fallback = run_cli(
            ["parse", "-c", "curl -H 'NoColon' 'http://host/'"],
            env={"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"},
        )
        self.assertEqual(fallback.returncode, 2)
        self.assertTrue(
            fallback.stderr.startswith("[x] curldiff: "), fallback.stderr
        )

        no_args = run_cli([])
        self.assertEqual(no_args.returncode, 2)
        self.assertIn("curldiff parse -c", no_args.stderr)
        self.assertIn("Try: curldiff --help", no_args.stderr)
        self.assertNotIn("Traceback", no_args.stderr)

        bad_flag = run_cli(["diff", "--bogus"])
        self.assertEqual(bad_flag.returncode, 2)
        self.assertTrue(
            bad_flag.stderr.startswith("✖ curldiff: error: "), bad_flag.stderr
        )
        self.assertIn("Try: curldiff diff", bad_flag.stderr)

    def test_missing_file_try_line_is_a_runnable_command(self):
        with tempfile.TemporaryDirectory() as directory:
            result = run_cli(
                ["diff", str(Path(directory) / "missing.json"), "current.json"]
            )
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(lines[1], "Try: curldiff diff baseline.json current.json")
        self.assertNotIn("Check the file path", result.stderr)

    def test_docs_match_the_reviewed_behavior(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("when there are differences", readme)
        self.assertIn("curldiff: ✖", readme)
        self.assertIn("distinct leaf paths", readme)
        self.assertIn("unique field paths", readme)

        review = (ROOT / "docs" / "DESIGN-REVIEW.md").read_text(encoding="utf-8")
        self.assertIn("52 tests at Round 2 (`4351717`)", review)
        self.assertIn("65 at Round 3 (`b5f5fa6`)", review)

        report = (ROOT / "docs" / "AC-REPORT.md").read_text(encoding="utf-8")
        self.assertIn('{\\"name\\": \\"widget\\"}', report)
        self.assertIn("Round 4", report)


if __name__ == "__main__":
    unittest.main()
