"""AC6: local serve UI and /api/replay."""

import json
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

from tests.helpers import FixtureServer, cli_env, free_port


def _get(url):
    with urllib.request.urlopen(url, timeout=5) as response:
        return response.status, response.headers.get("Content-Type", ""), response.read().decode("utf-8")


def _post_json(url, payload):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status, json.loads(response.read().decode("utf-8"))


class ServeTests(unittest.TestCase):
    def test_serve_page_and_replay_api(self):
        with FixtureServer({"ok": True, "count": 1}) as fixture, tempfile.TemporaryDirectory() as directory:
            port = free_port()
            process = subprocess.Popen(
                [sys.executable, "-m", "curldiff", "serve", "--host", "127.0.0.1", "--port", str(port)],
                cwd=directory,
                env=cli_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            try:
                base = "http://127.0.0.1:%d" % port
                deadline = time.time() + 10
                last_error = None
                while time.time() < deadline:
                    if process.poll() is not None:
                        stdout, stderr = process.communicate()
                        self.fail("serve exited early (code %s): %s %s" % (process.returncode, stdout, stderr))
                    try:
                        status, content_type, html = _get(base + "/")
                        break
                    except Exception as exc:  # server not accepting connections yet
                        last_error = exc
                        time.sleep(0.05)
                else:
                    self.fail("serve did not start in time: %r" % (last_error,))

                self.assertEqual(status, 200)
                self.assertIn("text/html", content_type)
                self.assertIn("<textarea", html)
                self.assertIn("Replay", html)

                curl = "curl -X GET '%s/api/data'" % fixture.url
                status, data = _post_json(base + "/api/replay", {"curl": curl})
                self.assertEqual(status, 200)
                self.assertEqual(data["status"], 0, data)
                self.assertTrue(data["baseline_saved"])

                fixture.payload = {"ok": True, "count": 2}
                status, data = _post_json(base + "/api/replay", {"curl": curl})
                self.assertEqual(status, 200)
                self.assertEqual(data["status"], 1, data)
                self.assertEqual(
                    data["diff"],
                    [{"type": "value_changed", "path": "count", "from": 1, "to": 2}],
                )

                status, data = _post_json(base + "/api/replay", {"curl": curl, "ignore": "count"})
                self.assertEqual(data["status"], 0, data)
                self.assertEqual(data["diff"], [])

                status, data = _post_json(base + "/api/replay", {"curl": curl, "save": True})
                self.assertEqual(data["status"], 0, data)
                self.assertTrue(data["baseline_saved"])

                status, data = _post_json(base + "/api/replay", {"curl": curl})
                self.assertEqual(data["status"], 0, data)
                self.assertEqual(data["diff"], [])

                status, data = _post_json(base + "/api/replay", {"curl": "curl -H 'NoColon' 'http://host/'"})
                self.assertEqual(status, 200)
                self.assertEqual(data["status"], 2)
                self.assertIn("error", data)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                if process.stdout is not None:
                    process.stdout.close()
                if process.stderr is not None:
                    process.stderr.close()
            self.assertIsNotNone(process.poll())

    def test_api_rejects_bad_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            port = free_port()
            process = subprocess.Popen(
                [sys.executable, "-m", "curldiff", "serve", "--host", "127.0.0.1", "--port", str(port)],
                cwd=directory,
                env=cli_env(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            try:
                base = "http://127.0.0.1:%d" % port
                deadline = time.time() + 10
                while time.time() < deadline:
                    if process.poll() is not None:
                        stdout, stderr = process.communicate()
                        self.fail("serve exited early: %s %s" % (stdout, stderr))
                    try:
                        _get(base + "/")
                        break
                    except Exception:
                        time.sleep(0.05)
                else:
                    self.fail("serve did not start in time")

                with self.assertRaises(urllib.error.HTTPError) as caught:
                    _post_json(base + "/api/replay", {"curl": ""})
                self.assertEqual(caught.exception.code, 400)
                body = json.loads(caught.exception.read().decode("utf-8"))
                self.assertEqual(body["status"], 2)

                with self.assertRaises(urllib.error.HTTPError) as caught:
                    _post_json(base + "/api/replay", {"curl": "curl http://host", "save": "yes"})
                self.assertEqual(caught.exception.code, 400)
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                if process.stdout is not None:
                    process.stdout.close()
                if process.stderr is not None:
                    process.stderr.close()


if __name__ == "__main__":
    unittest.main()
