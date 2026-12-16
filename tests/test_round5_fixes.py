"""Regression tests for the round 5 polish review findings."""

import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path

from curldiff import serve
from tests.helpers import run_cli


def _write(path, text):
    path.write_text(text, encoding="utf-8")
    return path


class Ipv6ServeHintTests(unittest.TestCase):
    """P2: CLI hints take a bare IPv6 host while URLs keep brackets."""

    def test_rejection_hint_host_is_accepted_by_the_cli(self):
        try:
            server = serve._Server6(("::1", 0), serve.Handler)
        except OSError as exc:
            self.skipTest("IPv6 loopback unavailable: %s" % exc)

        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            api_hint = serve._api_hint(server)
            connection = http.client.HTTPConnection("::1", port, timeout=5)
            try:
                connection.request(
                    "POST",
                    "/api/replay",
                    body=b"{}",
                    headers={
                        "Host": "evil.example",
                        "Content-Type": "application/json",
                    },
                )
                response = connection.getresponse()
                status = response.status
                payload = json.loads(response.read().decode("utf-8"))
            finally:
                connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

        self.assertEqual(status, 403, payload)
        self.assertIn("http://[::1]:%d/api/replay" % port, api_hint)
        hint = payload["hint"]
        self.assertEqual(hint, "curldiff serve --host ::1 --port %d" % port)
        match = re.match(r"^curldiff serve --host (\S+) --port (\d+)$", hint)
        self.assertIsNotNone(match, hint)
        host_value = match.group(1)
        self.assertEqual(host_value, "::1")

        # Pass the suggested --host to the CLI. An out-of-range port makes the
        # command exit before binding, after host validation.
        result = run_cli(["serve", "--host", host_value, "--port", "70000"])
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertNotIn("host must be a loopback address", result.stderr)
        self.assertIn("port must be between 0 and 65535", result.stderr)

    def test_url_hints_keep_ipv6_brackets(self):
        fake = type("FakeServer", (), {"server_address": ("::1", 54123)})()
        self.assertIn("http://[::1]:54123/api/replay", serve._api_hint(fake))
        self.assertEqual(
            serve._serve_command("::1", 54123),
            "curldiff serve --host ::1 --port 54123",
        )


class PathIdentityCounterTests(unittest.TestCase):
    """P2: counters identify leaves by path segments, not dotted strings."""

    def test_colliding_display_paths_are_distinct_compared_leaves(self):
        with tempfile.TemporaryDirectory() as directory:
            before = _write(Path(directory) / "before.json", "{}")
            after = _write(
                Path(directory) / "after.json", '{"a.b": 1, "a": {"b": 2}}'
            )
            result = run_cli(["diff", str(before), str(after)])

        self.assertEqual(result.returncode, 1, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertRegex(
            lines[0], r"^⚠ 2 differences  \(\d+ ms, 2 fields compared\)$"
        )

    def test_colliding_display_paths_are_distinct_ignored_leaves(self):
        with tempfile.TemporaryDirectory() as directory:
            before = _write(Path(directory) / "before.json", "{}")
            after = _write(
                Path(directory) / "after.json", '{"a.b": 1, "a": {"b": 2}}'
            )
            result = run_cli(
                ["diff", str(before), str(after), "--ignore", "a.b"]
            )

        self.assertEqual(result.returncode, 1, result.stderr)
        lines = result.stdout.strip().splitlines()
        self.assertRegex(
            lines[0],
            r"^⚠ 1 difference  \(\d+ ms, 0 fields compared · 2 ignored\)$",
        )


class InvalidUtf8DiffInputTests(unittest.TestCase):
    """P3: invalid UTF-8 file input gets a file-specific diagnostic."""

    def test_invalid_utf8_file_names_the_file_and_uses_a_diff_hint(self):
        with tempfile.TemporaryDirectory() as directory:
            baseline = _write(Path(directory) / "baseline.json", "{}")
            bad = Path(directory) / "bad.json"
            bad.write_bytes(b'{"a": 1}\xff')
            result = run_cli(
                ["diff", str(baseline), str(bad), "--json"]
            )

        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertTrue(
            lines[0].startswith("✖ curldiff: cannot read "), result.stderr
        )
        self.assertIn(str(bad), lines[0])
        self.assertIn("can't decode byte 0xff", lines[0])
        self.assertEqual(lines[1], "Try: curldiff diff baseline.json current.json")
        self.assertNotIn("unexpected error", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
