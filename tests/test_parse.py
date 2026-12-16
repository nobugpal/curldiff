"""AC1: curl parsing."""

import base64
import json
import unittest

from tests.helpers import run_cli

FIXTURE_CURL = (
    "curl -X POST 'http://host/api/x?a=1' "
    "-H 'Content-Type: application/json' -H 'X-Token: abc' "
    "-d '{\"a\":1}'"
)


class ParseTests(unittest.TestCase):
    def test_fixture_curl(self):
        result = run_cli(["parse", "-c", FIXTURE_CURL, "--json"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "method": "POST",
                "url": "http://host/api/x?a=1",
                "headers": {
                    "Content-Type": "application/json",
                    "X-Token": "abc",
                },
                "body": '{"a":1}',
            },
        )

    def test_method_defaults(self):
        get_result = run_cli(["parse", "-c", "curl 'http://host/api/x'"])
        self.assertEqual(get_result.returncode, 0, get_result.stderr)
        get_request = json.loads(get_result.stdout)
        self.assertEqual(get_request["method"], "GET")
        self.assertEqual(get_request["body"], "")

        post_result = run_cli(["parse", "-c", "curl -H 'X-Token: abc' -d 'a=1' 'http://host/api/x'"])
        self.assertEqual(post_result.returncode, 0, post_result.stderr)
        post_request = json.loads(post_result.stdout)
        self.assertEqual(post_request["method"], "POST")
        self.assertEqual(post_request["body"], "a=1")

        explicit_get = run_cli(["parse", "-c", "curl -X GET -d 'a=1' 'http://host/api/x'"])
        self.assertEqual(explicit_get.returncode, 0, explicit_get.stderr)
        self.assertEqual(json.loads(explicit_get.stdout)["method"], "GET")

    def test_url_and_double_quoted_arguments(self):
        curl = 'curl --url "http://host/api/x?q=1" -X PUT -H "Accept: application/json" -d "{\\"a\\": 1}"'
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["method"], "PUT")
        self.assertEqual(request["url"], "http://host/api/x?q=1")
        self.assertEqual(request["headers"]["Accept"], "application/json")
        self.assertEqual(request["body"], '{"a": 1}')

    def test_bare_url_after_flags(self):
        curl = "curl -s -L 'http://host/first' --url 'http://host/second'"
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["url"], "http://host/second")
        self.assertEqual(request["method"], "GET")

    def test_data_variants(self):
        for flag in ("-d", "--data", "--data-raw", "--data-binary"):
            with self.subTest(flag=flag):
                result = run_cli(["parse", "-c", "curl %s '{\"k\": 1}' 'http://host/api/x'" % flag])
                self.assertEqual(result.returncode, 0, result.stderr)
                request = json.loads(result.stdout)
                self.assertEqual(request["method"], "POST")
                self.assertEqual(request["body"], '{"k": 1}')

    def test_basic_auth(self):
        result = run_cli(["parse", "-c", "curl -u 'alice:s3cret' 'http://host/api/x'"])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        expected = "Basic " + base64.b64encode(b"alice:s3cret").decode("ascii")
        self.assertEqual(request["headers"]["Authorization"], expected)

    def test_compressed_adds_accept_encoding(self):
        result = run_cli(["parse", "-c", "curl --compressed 'http://host/api/x'"])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertIn("gzip", request["headers"]["Accept-Encoding"])

    def test_unknown_flags_taking_values_do_not_crash(self):
        curl = "curl --made-up-flag value --retry 3 --connect-timeout 2 -s -L 'http://host/ok'"
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["url"], "http://host/ok")
        self.assertEqual(request["method"], "GET")

    def test_attached_short_option_values(self):
        curl = "curl -XPOST -H'X-Token: abc' -d'{\"a\":1}' 'http://host/api/x'"
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["headers"], {"X-Token": "abc"})
        self.assertEqual(request["body"], '{"a":1}')

    def test_get_flag_moves_data_to_query(self):
        result = run_cli(["parse", "-c", "curl -G -d 'a=1' 'http://host/path'"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {"method": "GET", "url": "http://host/path?a=1", "headers": {}, "body": ""},
        )

        result = run_cli(
            ["parse", "-c", "curl --get -d 'a=1' --data 'b=2' 'http://host/path?existing=1'"]
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["method"], "GET")
        self.assertEqual(request["url"], "http://host/path?existing=1&a=1&b=2")
        self.assertEqual(request["body"], "")

        result = run_cli(["parse", "-c", "curl -X POST -G -d 'a=1' 'http://host/path'"])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["url"], "http://host/path?a=1")
        self.assertEqual(request["body"], "")

    def test_repeated_data_options_accumulate(self):
        curl = (
            "curl -d 'a=1' --data 'b=2' --data-raw 'c=3' --data-binary 'd=4' "
            "'http://host/path'"
        )
        result = run_cli(["parse", "-c", curl])
        self.assertEqual(result.returncode, 0, result.stderr)
        request = json.loads(result.stdout)
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["url"], "http://host/path")
        self.assertEqual(request["body"], "a=1&b=2&c=3&d=4")

        result = run_cli(["parse", "-c", "curl -d 'a=1' -d 'b=2' 'http://host/path'"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["body"], "a=1&b=2")

    def test_unparseable_input_exits_two(self):
        for curl in (
            "curl 'http://host/unclosed",
            "curl -X POST",
            "curl -H 'MissingColon' 'http://host/api/x'",
            "curl -u nocolon 'http://host/api/x'",
            "",
        ):
            with self.subTest(curl=curl):
                result = run_cli(["parse", "-c", curl])
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr.strip())


if __name__ == "__main__":
    unittest.main()
