"""AC4: replay, baselines, and --save."""

import gzip
import json
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from curldiff import replay
from curldiff.errors import CurldiffError
from tests.helpers import FixtureServer, run_cli


class ReplayTests(unittest.TestCase):
    def test_replay_saves_baseline_diffs_and_resaves(self):
        payload = {"ok": True, "count": 1, "user": {"name": "Ada"}}
        with FixtureServer(payload) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl -X GET '%s/api/data'" % server.url

            first = run_cli(["replay", "-c", curl, "--label", "t"], cwd=directory)
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertIn("baseline saved", first.stdout)

            baseline = Path(directory) / ".curldiff" / "baselines" / "t.json"
            self.assertTrue(baseline.is_file())
            saved = json.loads(baseline.read_text(encoding="utf-8"))
            self.assertEqual(saved["body"], payload)
            self.assertEqual(saved["meta"]["label"], "t")
            self.assertEqual(saved["meta"]["method"], "GET")
            self.assertEqual(saved["meta"]["url"], server.url + "/api/data")
            self.assertEqual(saved["meta"]["http_status"], 200)
            self.assertIn("saved_at", saved["meta"])
            self.assertEqual(server.requests[-1]["method"], "GET")

            unchanged = run_cli(["replay", "-c", curl, "--label", "t"], cwd=directory)
            self.assertEqual(unchanged.returncode, 0, unchanged.stderr)
            self.assertIn("no differences", unchanged.stdout)

            server.payload = {"ok": True, "count": 2, "user": {"name": "Ada"}}
            changed = run_cli(["replay", "-c", curl, "--label", "t"], cwd=directory)
            self.assertEqual(changed.returncode, 1, changed.stderr)
            self.assertIn("value_changed", changed.stdout)
            self.assertIn("count", changed.stdout)

            changed_json = run_cli(["replay", "-c", curl, "--label", "t", "--format", "json"], cwd=directory)
            self.assertEqual(changed_json.returncode, 1, changed_json.stderr)
            self.assertEqual(
                json.loads(changed_json.stdout),
                {
                    "status": 1,
                    "diff": [{"type": "value_changed", "path": "count", "from": 1, "to": 2}],
                },
            )

            resaved = run_cli(["replay", "-c", curl, "--label", "t", "--save"], cwd=directory)
            self.assertEqual(resaved.returncode, 0, resaved.stderr)
            self.assertIn("baseline saved", resaved.stdout)
            saved_again = json.loads(baseline.read_text(encoding="utf-8"))
            self.assertEqual(saved_again["body"]["count"], 2)

            clean = run_cli(["replay", "-c", curl, "--label", "t"], cwd=directory)
            self.assertEqual(clean.returncode, 0, clean.stderr)
            self.assertIn("no differences", clean.stdout)

    def test_replay_posts_headers_and_body(self):
        with FixtureServer({"created": True}) as server, tempfile.TemporaryDirectory() as directory:
            curl = (
                "curl -X POST '%s/api/items' "
                "-H 'Content-Type: application/json' -H 'X-Token: abc' "
                "-d '{\"name\":\"Ada\"}'"
            ) % server.url
            result = run_cli(["replay", "-c", curl, "--label", "create"], cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("baseline saved", result.stdout)
            request = server.requests[-1]
            self.assertEqual(request["method"], "POST")
            self.assertEqual(request["path"], "/api/items")
            self.assertEqual(request["headers"].get("Content-Type"), "application/json")
            self.assertEqual(request["headers"].get("X-Token"), "abc")
            self.assertEqual(request["body"], '{"name":"Ada"}')
            self.assertTrue((Path(directory) / ".curldiff" / "baselines" / "create.json").is_file())

    def test_replay_ignore_and_default_label(self):
        with FixtureServer({"timestamp": "t1", "value": 1}) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl '%s/api/data'" % server.url
            first = run_cli(["replay", "-c", curl], cwd=directory)
            self.assertEqual(first.returncode, 0, first.stderr)
            baselines = list((Path(directory) / ".curldiff" / "baselines").glob("*.json"))
            self.assertEqual(len(baselines), 1)
            self.assertTrue(baselines[0].name.startswith("get-http-127-0-0-1-"))

            server.payload = {"timestamp": "t2", "value": 1}
            ignored = run_cli(["replay", "-c", curl, "--ignore", "timestamp"], cwd=directory)
            self.assertEqual(ignored.returncode, 0, ignored.stderr)
            self.assertIn("no differences", ignored.stdout)

            reported = run_cli(["replay", "-c", curl], cwd=directory)
            self.assertEqual(reported.returncode, 1, reported.stderr)
            self.assertIn("timestamp", reported.stdout)

    def test_replay_invalid_timeout_and_label_exit_two(self):
        with FixtureServer({"ok": True}) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl '%s/api/data'" % server.url
            bad_timeout = run_cli(["replay", "-c", curl, "--timeout", "0"], cwd=directory)
            self.assertEqual(bad_timeout.returncode, 2)

            bad_label = run_cli(["replay", "-c", curl, "--label", "../escape"], cwd=directory)
            self.assertEqual(bad_label.returncode, 2)
            self.assertFalse((Path(directory) / ".curldiff").exists())

    def test_oversized_raw_body_is_rejected(self):
        with FixtureServer({"data": "x" * 5000}) as server, tempfile.TemporaryDirectory() as directory:
            curl = "curl '%s/api/data'" % server.url
            with mock.patch.object(replay, "MAX_RESPONSE_BYTES", 256):
                with self.assertRaises(CurldiffError) as caught:
                    replay.replay_request(curl, label="raw", baseline_dir=directory)
            self.assertIn("exceeds", str(caught.exception))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_oversized_compressed_body_is_rejected(self):
        raw_json = json.dumps({"data": "x" * 100000}).encode("utf-8")
        compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
        raw_deflate = compressor.compress(raw_json) + compressor.flush()
        cases = (
            ("gzip", gzip.compress(raw_json)),
            ("deflate", zlib.compress(raw_json)),
            ("deflate-raw", raw_deflate),
        )
        for label, compressed in cases:
            with self.subTest(encoding=label):
                self.assertLess(len(compressed), 1024)
                content_encoding = "deflate" if label == "deflate-raw" else label
                with FixtureServer(raw_body=compressed, headers={"Content-Encoding": content_encoding}) as server:
                    with tempfile.TemporaryDirectory() as directory:
                        curl = "curl '%s/api/data'" % server.url
                        with mock.patch.object(replay, "MAX_RESPONSE_BYTES", 1024):
                            with self.assertRaises(CurldiffError) as caught:
                                replay.replay_request(curl, label="bomb", baseline_dir=directory)
                        self.assertIn("exceeds", str(caught.exception))
                        self.assertEqual(list(Path(directory).iterdir()), [])

    def test_compressed_body_under_cap_still_decodes(self):
        raw_json = json.dumps({"ok": True, "count": 7}).encode("utf-8")
        cases = (
            ("gzip", gzip.compress(raw_json)),
            ("deflate", zlib.compress(raw_json)),
        )
        for encoding, compressed in cases:
            with self.subTest(encoding=encoding):
                with FixtureServer(raw_body=compressed, headers={"Content-Encoding": encoding}) as server:
                    with tempfile.TemporaryDirectory() as directory:
                        curl = "curl '%s/api/data'" % server.url
                        with mock.patch.object(replay, "MAX_RESPONSE_BYTES", 1024):
                            result = replay.replay_request(curl, label="small", baseline_dir=directory)
                        self.assertEqual(result["status"], 0)
                        self.assertTrue(result["baseline_saved"])


if __name__ == "__main__":
    unittest.main()
