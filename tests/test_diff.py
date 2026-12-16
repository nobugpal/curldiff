"""AC2: structural JSON diff semantics."""

import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import run_cli


class DiffTests(unittest.TestCase):
    def _write_pair(self, directory, before, after):
        first = Path(directory) / "a.json"
        second = Path(directory) / "b.json"
        first.write_text(json.dumps(before), encoding="utf-8")
        second.write_text(json.dumps(after), encoding="utf-8")
        return first, second

    def test_four_typed_entries(self):
        before = {
            "same": {"nested": True},
            "removed": "old",
            "value": "before",
            "typed": 1,
        }
        after = {
            "same": {"nested": True},
            "added": "new",
            "value": "after",
            "typed": "1",
        }
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory, before, after)
            result = run_cli(["diff", str(first), str(second), "--format", "json"])
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(
                json.loads(result.stdout),
                [
                    {"type": "added", "path": "added", "value": "new"},
                    {"type": "removed", "path": "removed", "value": "old"},
                    {
                        "type": "type_changed",
                        "path": "typed",
                        "from_type": "number",
                        "to_type": "string",
                    },
                    {
                        "type": "value_changed",
                        "path": "value",
                        "from": "before",
                        "to": "after",
                    },
                ],
            )

    def test_identical_files_exit_zero_with_empty_diff(self):
        payload = {"data": {"items": [1, 2, {"id": 3}]}, "ok": True}
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory, payload, payload)
            result = run_cli(["diff", str(first), str(second), "--format", "json"])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), [])

    def test_nested_objects_and_array_indices(self):
        before = {"data": {"items": [{"id": 1, "name": "a"}, {"id": 2}, "tail"]}}
        after = {"data": {"items": [{"id": 1, "name": "b"}, {"id": 3}], "extra": True}}
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory, before, after)
            result = run_cli(["diff", str(first), str(second), "--format", "json"])
            self.assertEqual(result.returncode, 1, result.stderr)
            entries = json.loads(result.stdout)
            self.assertEqual(
                entries,
                [
                    {"type": "added", "path": "data.extra", "value": True},
                    {
                        "type": "value_changed",
                        "path": "data.items[0].name",
                        "from": "a",
                        "to": "b",
                    },
                    {
                        "type": "value_changed",
                        "path": "data.items[1].id",
                        "from": 2,
                        "to": 3,
                    },
                    {"type": "removed", "path": "data.items[2]", "value": "tail"},
                ],
            )

    def test_array_element_type_change(self):
        before = {"items": [1, None, {"a": 1}]}
        after = {"items": [1, "null", [1]]}
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory, before, after)
            result = run_cli(["diff", str(first), str(second), "--format", "json"])
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(
                json.loads(result.stdout),
                [
                    {
                        "type": "type_changed",
                        "path": "items[1]",
                        "from_type": "null",
                        "to_type": "string",
                    },
                    {
                        "type": "type_changed",
                        "path": "items[2]",
                        "from_type": "object",
                        "to_type": "array",
                    },
                ],
            )

    def test_text_format_mentions_type_and_path(self):
        with tempfile.TemporaryDirectory() as directory:
            first, second = self._write_pair(directory, {"count": 1}, {"count": 2})
            result = run_cli(["diff", str(first), str(second)])
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("value_changed count: 1 -> 2", result.stdout)


if __name__ == "__main__":
    unittest.main()
