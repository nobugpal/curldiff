"""AC5: exit codes 0, 1, and 2 via subprocess CLI calls."""

import json
import socket
import tempfile
import unittest
from pathlib import Path

from tests.helpers import run_cli


class ExitCodeTests(unittest.TestCase):
    def test_parse_success_is_zero(self):
        result = run_cli(["parse", "-c", "curl 'http://host/api/x'"])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_diff_equal_is_zero_and_different_is_one(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "a.json"
            second = Path(directory) / "b.json"
            third = Path(directory) / "c.json"
            first.write_text(json.dumps({"a": 1}), encoding="utf-8")
            second.write_text(json.dumps({"a": 1}), encoding="utf-8")
            third.write_text(json.dumps({"a": 2}), encoding="utf-8")

            same = run_cli(["diff", str(first), str(second)])
            self.assertEqual(same.returncode, 0, same.stderr)

            different = run_cli(["diff", str(first), str(third)])
            self.assertEqual(different.returncode, 1, different.stderr)

    def test_parse_errors_are_two(self):
        for curl in ("curl 'http://host/unclosed", "curl -X POST", "not-a-url"):
            with self.subTest(curl=curl):
                result = run_cli(["parse", "-c", curl])
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr.strip())

    def test_diff_errors_are_two(self):
        with tempfile.TemporaryDirectory() as directory:
            valid = Path(directory) / "valid.json"
            invalid = Path(directory) / "invalid.json"
            missing = Path(directory) / "missing.json"
            valid.write_text(json.dumps({"a": 1}), encoding="utf-8")
            invalid.write_text("{not json", encoding="utf-8")

            unreadable = run_cli(["diff", str(valid), str(missing)])
            self.assertEqual(unreadable.returncode, 2)
            self.assertTrue(unreadable.stderr.strip())

            malformed = run_cli(["diff", str(valid), str(invalid)])
            self.assertEqual(malformed.returncode, 2)
            self.assertTrue(malformed.stderr.strip())

    def test_replay_request_and_parse_errors_are_two(self):
        parse_error = run_cli(["replay", "-c", "curl -H 'NoColon' 'http://host/'"])
        self.assertEqual(parse_error.returncode, 2)

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryDirectory() as directory:
            unreachable = run_cli(
                ["replay", "-c", "curl 'http://127.0.0.1:%d/'" % port, "--timeout", "1"],
                cwd=directory,
            )
            self.assertEqual(unreachable.returncode, 2)
            self.assertTrue(unreachable.stderr.strip())

    def test_serve_refuses_non_loopback_host(self):
        result = run_cli(["serve", "--host", "0.0.0.0", "--port", "0"])
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
