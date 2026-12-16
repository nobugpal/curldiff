"""Parse a curl command line into a small, normalized HTTP request."""

import base64
import os
import re
import shlex
from urllib.parse import urlparse

from .errors import CurldiffError


class ParseError(CurldiffError):
    """The curl command line could not be turned into a request."""

    DEFAULT_HINT = "curldiff parse -c \"curl 'http://localhost:3000/api/users/1'\""

    def __init__(self, message, hint=None):
        super().__init__(message, hint or self.DEFAULT_HINT)


# Flags that do not consume the following token.  This list only needs to be
# good enough to keep common, harmless curl flags from swallowing a URL.
_BOOLEAN_FLAGS = {
    "-L", "--location",
    "-k", "--insecure",
    "-s", "--silent",
    "-S", "--show-error",
    "-i", "--include",
    "-I", "--head",
    "-v", "--verbose",
    "-f", "--fail",
    "--fail-with-body",
    "-g", "--globoff",
    "-N", "--no-buffer",
    "-4", "--ipv4",
    "-6", "--ipv6",
    "-q", "--disable",
    "-n", "--netrc",
    "--http1.0", "--http1.1", "--http2", "--http2-prior-knowledge",
    "--http3", "--http3-only",
    "--tlsv1.2", "--tlsv1.3",
    "--no-progress-meter",
    "--raw",
}

# Common curl flags that take a value.  Unknown flags fall back to a
# conservative heuristic below so that, for example, "--retry 3" does not
# treat "3" as the request URL.
_VALUE_FLAGS = {
    "-o", "--output",
    "-A", "--user-agent",
    "-e", "--referer",
    "-b", "--cookie",
    "-c", "--cookie-jar",
    "-F", "--form",
    "--form-string",
    "-m", "--max-time",
    "--connect-timeout",
    "--retry", "--retry-delay", "--retry-max-time",
    "-x", "--proxy",
    "-U", "--proxy-user",
    "-w", "--write-out",
    "--resolve", "--connect-to",
    "--cacert", "--capath", "--cert", "--key",
    "--ciphers", "--pass",
    "--interface", "--local-port",
    "--limit-rate", "--max-redirs",
    "--dns-servers",
    "--unix-socket", "--abstract-unix-socket",
    "--oauth2-bearer", "--aws-sigv4",
    "-K", "--config",
    "--json",
    "-T", "--upload-file",
    "--data-urlencode",
    "--url-query",
    "--trace", "--trace-ascii", "--stderr",
}

_SHORT_WITH_VALUE = {"-X", "-H", "-d", "-u", "-A", "-e", "-b", "-m"}

# RFC 7230 token (header names and methods).
_TOKEN_RE = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")


def _has_control_chars(value):
    return any((ord(char) < 32 and char != "\t") or ord(char) == 127 for char in value)


def _is_http_url(value):
    if not value or any(ch.isspace() for ch in value) or _has_control_chars(value):
        return False
    try:
        parsed = urlparse(value)
        parsed.port  # raises ValueError for an invalid port
    except ValueError:
        return False
    return parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)


def _next_value(tokens, index, inline, display):
    if inline is not None:
        return inline, index + 1
    if index + 1 >= len(tokens):
        raise ParseError("option %s requires a value" % display)
    return tokens[index + 1], index + 2


def _parse_header(value):
    if ":" not in value:
        raise ParseError("header must look like 'Name: value': %r" % value)
    name, header_value = value.split(":", 1)
    name = name.strip()
    if not name:
        raise ParseError("header name cannot be empty")
    if not _TOKEN_RE.match(name):
        raise ParseError("invalid header name: %r" % name)
    return name, header_value.strip()


def _set_header(headers, name, value):
    if _has_control_chars(value):
        raise ParseError("invalid control character in value for header %s" % name)
    # Keep one header per name, case-insensitively, while preserving the
    # spelling and insertion order of the most recent occurrence.
    for existing in tuple(headers):
        if existing.lower() == name.lower():
            del headers[existing]
    headers[name] = value


def _append_query(url, data):
    base, hash_mark, fragment = url.partition("#")
    if "?" not in base:
        base = "%s?%s" % (base, data)
    elif base.endswith(("?", "&")):
        base = base + data
    else:
        base = "%s&%s" % (base, data)
    return base + hash_mark + fragment


def parse_curl(command):
    """Return ``{method, url, headers, body}`` for a curl command string."""
    if not isinstance(command, str) or not command.strip():
        raise ParseError("empty curl command")

    try:
        tokens = shlex.split(command, posix=True)
    except ValueError as exc:
        raise ParseError("cannot parse curl command: %s" % exc) from exc

    if tokens and os.path.basename(tokens[0]).lower() in ("curl", "curl.exe"):
        tokens = tokens[1:]
    if not tokens:
        raise ParseError("no arguments after curl")

    method = None
    url = None
    headers = {}
    data_parts = []
    get_mode = False
    compressed = False
    index = 0

    while index < len(tokens):
        token = tokens[index]

        if token == "--":
            for rest in tokens[index + 1:]:
                if not _is_http_url(rest):
                    raise ParseError("invalid URL: %r" % rest)
                if url is not None and url != rest:
                    raise ParseError("multiple URLs are not supported: %r" % rest)
                url = rest
            break

        if not token.startswith("-") or token == "-":
            if not _is_http_url(token):
                raise ParseError("invalid URL: %r" % token)
            if url is not None and url != token:
                # Unknown flags never swallow a URL-shaped token, so a second
                # positional URL is ambiguous rather than an override.
                raise ParseError("multiple URLs are not supported: %r" % token)
            url = token
            index += 1
            continue

        inline = None
        name = token
        if token.startswith("--") and "=" in token:
            name, inline = token.split("=", 1)
        elif not token.startswith("--") and len(token) > 2 and token[:2] in _SHORT_WITH_VALUE:
            name, inline = token[:2], token[2:]

        if name in ("-X", "--request"):
            value, index = _next_value(tokens, index, inline, token)
            method = value.strip().upper()
            if not method:
                raise ParseError("request method cannot be empty")
            if not _TOKEN_RE.match(method):
                raise ParseError("invalid request method: %r" % value)
        elif name in ("-H", "--header"):
            value, index = _next_value(tokens, index, inline, token)
            header_name, header_value = _parse_header(value)
            _set_header(headers, header_name, header_value)
        elif name in ("-d", "--data", "--data-raw", "--data-binary"):
            value, index = _next_value(tokens, index, inline, token)
            data_parts.append(value)
        elif name in ("-G", "--get"):
            get_mode = True
            index += 1
        elif name == "--compressed":
            compressed = True
            index += 1
        elif name in ("-u", "--user"):
            value, index = _next_value(tokens, index, inline, token)
            if ":" not in value:
                raise ParseError("option %s expects user:pass" % token)
            user, pass_part = value.split(":", 1)
            encoded = base64.b64encode((user + ":" + pass_part).encode("utf-8")).decode("ascii")
            _set_header(headers, "Authorization", "Basic " + encoded)
        elif name in ("-A", "--user-agent"):
            value, index = _next_value(tokens, index, inline, token)
            _set_header(headers, "User-Agent", value)
        elif name in ("-e", "--referer"):
            value, index = _next_value(tokens, index, inline, token)
            _set_header(headers, "Referer", value)
        elif name in ("-b", "--cookie"):
            value, index = _next_value(tokens, index, inline, token)
            previous = next(
                (header_value for header_name, header_value in headers.items()
                 if header_name.lower() == "cookie"),
                None,
            )
            _set_header(headers, "Cookie", "%s; %s" % (previous, value) if previous else value)
        elif name == "--url":
            value, index = _next_value(tokens, index, inline, token)
            if not _is_http_url(value):
                raise ParseError("invalid URL: %r" % value)
            url = value
        elif name in _BOOLEAN_FLAGS:
            index += 1
        elif name in _VALUE_FLAGS:
            _, index = _next_value(tokens, index, inline, token)
        else:
            # Unknown flag.  If its next token looks like a value (rather than
            # another option or the request URL), skip it.
            if inline is not None:
                index += 1
            elif (
                index + 1 < len(tokens)
                and not tokens[index + 1].startswith("-")
                and not _is_http_url(tokens[index + 1])
            ):
                index += 2
            else:
                index += 1

    if not url:
        raise ParseError("no URL found in curl command")

    data = "&".join(data_parts) if data_parts else None
    if get_mode and data:
        url = _append_query(url, data)

    if method is None:
        if get_mode:
            method = "GET"
        else:
            method = "POST" if data_parts else "GET"

    if compressed and not any(key.lower() == "accept-encoding" for key in headers):
        headers["Accept-Encoding"] = "gzip, deflate"

    return {
        "method": method,
        "url": url,
        "headers": headers,
        "body": "" if get_mode else (data if data is not None else ""),
    }
