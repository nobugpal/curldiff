"""AC4: replay, baselines, and --save."""

import json
import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
