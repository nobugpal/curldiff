"""AC3: --ignore handling."""

import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import run_cli


class IgnoreTests(unittest.TestCase):
    def _run_diff(self, before, after, ignore=None, output_format="json"):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "a.json"
            second = Path(directory) / "b.json"
            first.write_text(json.dumps(before), encoding="utf-8")
            second.write_text(json.dumps(after), encoding="utf-8")
            args = ["diff", str(first), str(second), "--format", output_format]
            if ignore is not None:
                args.extend(["--ignore", ignore])
            return run_cli(args)

    def test_ignore_top_level_and_nested_final_segment(self):
        before = {"timestamp": "2026-01-01T00:00:00Z", "data": {"request_id": "req-1", "name": "Ada"}}
        after = {"timestamp": "2026-01-02T00:00:00Z", "data": {"request_id": "req-2", "name": "Ada"}}

        without_ignore = self._run_diff(before, after)
        self.assertEqual(without_ignore.returncode, 1, without_ignore.stderr)
        paths = [entry["path"] for entry in json.loads(without_ignore.stdout)]
        self.assertEqual(paths, ["data.request_id", "timestamp"])

        with_ignore = self._run_diff(before, after, ignore="timestamp,request_id")
        self.assertEqual(with_ignore.returncode, 0, with_ignore.stderr)
        self.assertEqual(json.loads(with_ignore.stdout), [])

        text = self._run_diff(before, after, ignore=" timestamp, request_id ", output_format="text")
        self.assertEqual(text.returncode, 0, text.stderr)
        self.assertIn("no differences", text.stdout)

    def test_dotted_path_matches_exact_path_only(self):
        before = {
            "data": {
                "meta": {"ts": 1, "keep": "x"},
                "other": {"ts": 1},
            }
        }
        after = {
            "data": {
                "meta": {"ts": 2, "keep": "x"},
                "other": {"ts": 2},
            }
        }
        result = self._run_diff(before, after, ignore="data.meta.ts")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            [{"type": "value_changed", "path": "data.other.ts", "from": 1, "to": 2}],
        )

        both = self._run_diff(before, after, ignore="data.meta.ts,data.other.ts")
        self.assertEqual(both.returncode, 0, both.stderr)
        self.assertEqual(json.loads(both.stdout), [])

    def test_final_segment_inside_array_and_indexed_path(self):
        before = {"items": [{"id": 1, "timestamp": "a"}, {"id": 2, "timestamp": "a"}]}
        after = {"items": [{"id": 9, "timestamp": "b"}, {"id": 2, "timestamp": "b"}]}

        leaf = self._run_diff(before, after, ignore="timestamp")
        self.assertEqual(leaf.returncode, 1, leaf.stderr)
        self.assertEqual(
            json.loads(leaf.stdout),
            [{"type": "value_changed", "path": "items[0].id", "from": 1, "to": 9}],
        )

        indexed = self._run_diff(before, after, ignore="timestamp,items[0].id")
        self.assertEqual(indexed.returncode, 0, indexed.stderr)
        self.assertEqual(json.loads(indexed.stdout), [])


if __name__ == "__main__":
    unittest.main()
