"""Polish round: CLI UX, curl tolerance, colors, and friendly errors."""

import io
import json
import os
import socket
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from curldiff import cli
from curldiff.diff import render_diff, structural_diff
from tests.helpers import FixtureServer, run_cli


class TtyBuffer(io.StringIO):
    def isatty(self):
        return True


class CliUxTests(unittest.TestCase):
    def test_version_flag(self):
        result = run_cli(["--version"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "curldiff 0.1.0")

    def test_help_lists_all_subcommands_and_each_help_exits_zero(self):
        result = run_cli(["--help"])
        self.assertEqual(result.returncode, 0, result.stderr)
        for name in ("parse", "replay", "diff", "serve"):
            self.assertIn(name, result.stdout)
            sub = run_cli([name, "--help"])
            self.assertEqual(sub.returncode, 0, sub.stderr)
            self.assertIn("usage:", sub.stdout.lower())

    def test_unknown_subcommand_and_flag_exit_two_without_traceback(self):
        bad_command = run_cli(["bogus"])
        self.assertEqual(bad_command.returncode, 2)
        self.assertIn("curldiff", bad_command.stderr)
        self.assertNotIn("Traceback", bad_command.stderr)

        bad_flag = run_cli(["parse", "-c", "curl http://host/x", "--bogus-flag"])
        self.assertEqual(bad_flag.returncode, 2)
        self.assertNotIn("Traceback", bad_flag.stderr)

        missing_command = run_cli([])
        self.assertEqual(missing_command.returncode, 2)
        self.assertNotIn("Traceback", missing_command.stderr)

    def test_json_flag_on_parse_replay_and_diff(self):
        parsed = run_cli(["parse", "-c", "curl http://host/x", "--json"])
        self.assertEqual(parsed.returncode, 0, parsed.stderr)
        self.assertEqual(json.loads(parsed.stdout)["url"], "http://host/x")

        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "a.json"
            second = Path(directory) / "b.json"
            first.write_text(json.dumps({"count": 1}), encoding="utf-8")
            second.write_text(json.dumps({"count": 2}), encoding="utf-8")
            diffed = run_cli(["diff", str(first), str(second), "--json"])
            self.assertEqual(diffed.returncode, 1, diffed.stderr)
            self.assertEqual(
                json.loads(diffed.stdout),
                [{"type": "value_changed", "path": "count", "from": 1, "to": 2}],
            )

        with FixtureServer({"ok": True}) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl '%s/api/data'" % server.url
            replayed = run_cli(["replay", "-c", curl, "--label", "js", "--json"], cwd=directory)
            self.assertEqual(replayed.returncode, 0, replayed.stderr)
            payload = json.loads(replayed.stdout)
            self.assertEqual(payload["status"], 0)
            self.assertTrue(payload["baseline_saved"])


class CurlToleranceTests(unittest.TestCase):
    def test_user_agent_referer_and_cookie_become_headers(self):
        curl = (
            "curl -A 'curldiff/0.1' -e 'http://ref.example/a' "
            "-b 'session=abc' --cookie 'theme=dark' 'http://host/api/x'"
        )
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        headers = json.loads(result.stdout)["headers"]
        self.assertEqual(headers["User-Agent"], "curldiff/0.1")
        self.assertEqual(headers["Referer"], "http://ref.example/a")
        self.assertEqual(headers["Cookie"], "session=abc; theme=dark")

    def test_long_forms_attached_short_forms_and_timeout_flags(self):
        curl = (
            "curl --user-agent 'ua' --referer 'http://r.example/' -bsession=1 "
            "-m 2 --connect-timeout 1 -L 'http://host/api/x'"
        )
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["headers"]["User-Agent"], "ua")
        self.assertEqual(request["headers"]["Referer"], "http://r.example/")
        self.assertEqual(request["headers"]["Cookie"], "session=1")
        self.assertEqual(request["url"], "http://host/api/x")
        self.assertEqual(request["method"], "GET")

    def test_unknown_value_flags_are_skipped(self):
        curl = "curl --totally-unknown value -A 'ua' --another-unknown=1 'http://host/ok'"
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["url"], "http://host/ok")
        self.assertEqual(request["headers"], {"User-Agent": "ua"})

    def test_replay_sends_curl_header_flags(self):
        with FixtureServer({"ok": True}) as server, tempfile.TemporaryDirectory() as directory:
            curl = (
                "curl -L -A 'ua-test' -e 'http://ref/' -b 'sid=1' "
                "--connect-timeout 1 -m 5 '%s/api/data'" % server.url
            )
            result = run_cli(["replay", "-c", curl, "--label", "headers"], cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            headers = {name.lower(): value for name, value in server.requests[-1]["headers"].items()}
            self.assertEqual(headers.get("user-agent"), "ua-test")
            self.assertEqual(headers.get("referer"), "http://ref/")
            self.assertEqual(headers.get("cookie"), "sid=1")


class FriendlyErrorTests(unittest.TestCase):
    def test_non_json_response_is_friendly_exit_two(self):
        with FixtureServer(raw_body=b"<html>not json</html>") as server:
            with tempfile.TemporaryDirectory() as directory:
                result = run_cli(
                    ["replay", "-c", "curl '%s/api/data'" % server.url, "--label", "html"],
                    cwd=directory,
                )
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertTrue(lines[0].startswith("✖ curldiff: "), result.stderr)
        self.assertTrue(lines[1].startswith("Try: "), result.stderr)
        self.assertIn("not valid JSON", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_connection_refused_is_friendly_exit_two(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with tempfile.TemporaryDirectory() as directory:
            result = run_cli(
                ["replay", "-c", "curl 'http://127.0.0.1:%d/'" % port, "--timeout", "2"],
                cwd=directory,
            )
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertTrue(lines[0].startswith("✖ curldiff: "), result.stderr)
        self.assertTrue(lines[1].startswith("Try: "), result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_timeout_is_friendly_exit_two(self):
        with FixtureServer({"ok": True}, delay=3) as server:
            with tempfile.TemporaryDirectory() as directory:
                result = run_cli(
                    ["replay", "-c", "curl '%s/slow'" % server.url, "--timeout", "0.3"],
                    cwd=directory,
                )
        self.assertEqual(result.returncode, 2)
        lines = result.stderr.strip().splitlines()
        self.assertEqual(len(lines), 2, result.stderr)
        self.assertTrue(lines[0].startswith("✖ curldiff: "), result.stderr)
        self.assertTrue(lines[1].startswith("Try: "), result.stderr)
        self.assertNotIn("Traceback", result.stderr)


class ColorTests(unittest.TestCase):
    def _entries(self):
        return structural_diff(
            {"removed": "old", "typed": 1, "value": "before"},
            {"added": "new", "typed": "1", "value": "after"},
        )

    def _write_pair(self, directory):
        first = Path(directory) / "a.json"
        second = Path(directory) / "b.json"
        first.write_text(
            json.dumps({"removed": "old", "typed": 1, "value": "before"}),
            encoding="utf-8",
        )
        second.write_text(
            json.dumps({"added": "new", "typed": "1", "value": "after"}),
            encoding="utf-8",
        )
        return first, second

    def test_render_diff_uses_semantic_ansi_colors(self):
        lines = render_diff(self._entries(), "text", color=True).splitlines()
        self.assertEqual(
            lines,
            [
                "  \x1b[32m✚ added added: \"new\"\x1b[0m",
                "  \x1b[31m✖ removed removed: \"old\"\x1b[0m",
                "  \x1b[33m! type_changed typed: number -> string\x1b[0m",
                "  \x1b[33m~ value_changed value: \"before\" -> \"after\"\x1b[0m",
            ],
        )

    def test_json_output_is_never_colored(self):
        output = render_diff(self._entries(), "json", color=True)
        self.assertNotIn("\x1b", output)
        self.assertEqual(json.loads(output), self._entries())

    def test_use_color_respects_tty_flags_and_no_color_env(self):
        auto = SimpleNamespace(no_color=False, color=False)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_COLOR", None)
            self.assertTrue(cli._use_color(auto, TtyBuffer()))
            self.assertFalse(cli._use_color(auto, io.StringIO()))
            self.assertFalse(
                cli._use_color(SimpleNamespace(no_color=True, color=False), TtyBuffer())
            )
            self.assertTrue(
                cli._use_color(SimpleNamespace(no_color=False, color=True), io.StringIO())
            )
            os.environ["NO_COLOR"] = "1"
            self.assertFalse(cli._use_color(auto, TtyBuffer()))
        os.environ.pop("NO_COLOR", None)

    def test_cli_piped_output_is_plain_and_forced_color_emits_ansi(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory)
            plain = run_cli(["diff", str(first), str(second)], env={"NO_COLOR": ""})
            self.assertEqual(plain.returncode, 1, plain.stderr)
            self.assertNotIn("\x1b", plain.stdout)
            self.assertIn("value_changed value: \"before\" -> \"after\"", plain.stdout)

            no_color = run_cli(["diff", str(first), str(second), "--no-color"], env={"NO_COLOR": ""})
            self.assertNotIn("\x1b", no_color.stdout)

            forced = run_cli(["diff", str(first), str(second), "--color"], env={"NO_COLOR": "1"})
            self.assertEqual(forced.returncode, 1, forced.stderr)
            self.assertIn("\x1b[32m✚ added added", forced.stdout)
            self.assertIn("\x1b[31m✖ removed removed", forced.stdout)

            conflict = run_cli(["diff", str(first), str(second), "--color", "--no-color"])
            self.assertEqual(conflict.returncode, 2)

    def test_cli_tty_output_is_colored_automatically(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory)
            buffer = TtyBuffer()
            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("NO_COLOR", None)
                with mock.patch.object(sys, "stdout", buffer):
                    code = cli.main(["diff", str(first), str(second)])
            self.assertEqual(code, 1)
            self.assertIn("\x1b[32m✚ added added", buffer.getvalue())
            self.assertIn("\x1b[31m✖ removed removed", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
