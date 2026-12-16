"""AC6: local serve UI and /api/replay."""

import http.client
import json
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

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


def _raw_post(port, headers, payload):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(
            "POST",
            "/api/replay",
            body=json.dumps(payload).encode("utf-8"),
            headers=headers,
        )
        response = connection.getresponse()
        return response.status, json.loads(response.read().decode("utf-8"))
    finally:
        connection.close()


def _stop_serve(process):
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


def _start_serve(directory):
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
    base = "http://127.0.0.1:%d" % port
    deadline = time.time() + 10
    last_error = None
    while time.time() < deadline:
        if process.poll() is not None:
            stdout, stderr = process.communicate()
            raise AssertionError(
                "serve exited early (code %s): %s %s" % (process.returncode, stdout, stderr)
            )
        try:
            _get(base + "/")
            return process, base, port
        except Exception as exc:  # server not accepting connections yet
            last_error = exc
            time.sleep(0.05)
    _stop_serve(process)
    raise AssertionError("serve did not start in time: %r" % (last_error,))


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

    def test_replay_api_rejects_non_json_cross_origin_and_bad_host(self):
        with FixtureServer({"ok": True}) as fixture, tempfile.TemporaryDirectory() as directory:
            process, base, port = _start_serve(directory)
            try:
                host = "127.0.0.1:%d" % port
                payload = {"curl": "curl '%s/api/data'" % fixture.url}

                status, data = _raw_post(port, {"Host": host}, payload)
                self.assertEqual(status, 415, data)
                self.assertEqual(data["status"], 2)

                status, data = _raw_post(port, {"Host": host, "Content-Type": "text/plain"}, payload)
                self.assertEqual(status, 415, data)
                self.assertEqual(data["status"], 2)

                other_port = port + 1 if port < 65535 else port - 1
                for bad_origin in (
                    "http://evil.example",
                    "http://127.0.0.1:%d" % other_port,
                    "null",
                ):
                    with self.subTest(origin=bad_origin):
                        status, data = _raw_post(
                            port,
                            {
                                "Host": host,
                                "Content-Type": "application/json",
                                "Origin": bad_origin,
                            },
                            payload,
                        )
                        self.assertEqual(status, 403, data)
                        self.assertEqual(data["status"], 2)

                for bad_host in (
                    "evil.example",
                    "127.0.0.1.evil.example:%d" % port,
                    "10.0.0.1:%d" % port,
                ):
                    with self.subTest(host=bad_host):
                        status, data = _raw_post(
                            port,
                            {"Host": bad_host, "Content-Type": "application/json"},
                            payload,
                        )
                        self.assertEqual(status, 403, data)
                        self.assertEqual(data["status"], 2)

                self.assertFalse((Path(directory) / ".curldiff").exists())

                for host_name in ("127.0.0.1", "localhost", "[::1]"):
                    with self.subTest(allowed=host_name):
                        status, data = _raw_post(
                            port,
                            {
                                "Host": "%s:%d" % (host_name, port),
                                "Origin": "http://%s:%d" % (host_name, port),
                                "Content-Type": "application/json; charset=utf-8",
                            },
                            payload,
                        )
                        self.assertEqual(status, 200, data)
                        self.assertEqual(data["status"], 0, data)

                self.assertTrue((Path(directory) / ".curldiff" / "baselines").is_dir())
                status, content_type, html = _get(base + "/")
                self.assertEqual(status, 200)
                self.assertIn("<textarea", html)
            finally:
                _stop_serve(process)


if __name__ == "__main__":
    unittest.main()
