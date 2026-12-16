"""Replay a curl request and compare its JSON response to a saved baseline."""

import http.client
import math
import re
import socket
import urllib.error
import urllib.request
import zlib
from datetime import datetime, timezone
from pathlib import Path

from .curl_parse import parse_curl
from .diff import (
    apply_ignores,
    count_compared_fields,
    count_fields,
    count_ignored_fields_both,
    structural_diff,
)
from .errors import CurldiffError
from .jsonutil import dumps_strict, loads_strict

DEFAULT_TIMEOUT = 30.0
REPLAY_HINT = "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users"
TIMEOUT_HINT = "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --timeout 30"
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
_LABEL_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_CHARSET_RE = re.compile(r"charset=([A-Za-z0-9._-]+)", re.IGNORECASE)


def default_label(method, url):
    """Build a filename-safe label from ``METHOD url``."""
    slug = re.sub(r"[^a-z0-9]+", "-", ("%s %s" % (method, url)).lower()).strip("-")
    return slug or "baseline"


def _validate_label(label):
    if not isinstance(label, str) or not _LABEL_RE.match(label) or label in (".", ".."):
        raise CurldiffError(
            "invalid label %r; use letters, digits, '.', '_' or '-'" % (label,),
            "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users",
        )


def _zlib_decompress_limited(raw, wbits, limit):
    decompressor = zlib.decompressobj(wbits)
    parts = []
    total = 0
    pending = raw
    while pending:
        remaining = limit - total
        piece = decompressor.decompress(pending, remaining + 1)
        total += len(piece)
        if total > limit:
            raise CurldiffError(
                "decompressed response body exceeds %d bytes" % limit,
                REPLAY_HINT,
            )
        if piece:
            parts.append(piece)
        tail = decompressor.unconsumed_tail
        if tail == pending and not piece:
            raise CurldiffError("cannot decompress response: no progress")
        pending = tail
    tail = decompressor.flush()
    total += len(tail)
    if total > limit:
        raise CurldiffError("decompressed response body exceeds %d bytes" % limit)
    if not decompressor.eof:
        raise zlib.error("incomplete or truncated compressed stream")
    if tail:
        parts.append(tail)
    return b"".join(parts)


def _decompress_limited(raw, encoding, limit):
    if encoding in ("gzip", "x-gzip"):
        try:
            return _zlib_decompress_limited(raw, 16 + zlib.MAX_WBITS, limit)
        except zlib.error as exc:
            raise CurldiffError("cannot decompress response: %s" % exc) from exc
    # Deflate is normally zlib-wrapped, but some servers send a raw stream.
    try:
        return _zlib_decompress_limited(raw, zlib.MAX_WBITS, limit)
    except zlib.error as exc:
        try:
            return _zlib_decompress_limited(raw, -zlib.MAX_WBITS, limit)
        except zlib.error as raw_exc:
            raise CurldiffError("cannot decompress response: %s" % raw_exc) from exc


def _decode_body(raw, headers):
    encoding = (headers.get("Content-Encoding") or "").strip().lower()
    if encoding in ("gzip", "x-gzip", "deflate"):
        raw = _decompress_limited(raw, encoding, MAX_RESPONSE_BYTES)
    elif encoding and encoding != "identity":
        raise CurldiffError("unsupported Content-Encoding: %s" % encoding, REPLAY_HINT)

    charset = None
    match = _CHARSET_RE.search(headers.get("Content-Type") or "")
    if match:
        charset = match.group(1)
    try:
        return raw.decode(charset or "utf-8-sig")
    except (LookupError, UnicodeDecodeError) as exc:
        raise CurldiffError(
            "response body is not valid %s: %s" % (charset or "UTF-8", exc),
            REPLAY_HINT,
        ) from exc


def _fetch_json(request_spec, timeout):
    body = request_spec["body"]
    try:
        data = body.encode("utf-8") if body != "" else None
        request = urllib.request.Request(
            request_spec["url"],
            data=data,
            headers=request_spec["headers"],
            method=request_spec["method"],
        )
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        # An HTTP error can still carry a JSON body worth diffing.
        response = exc
    except (urllib.error.URLError, OSError, ValueError, OverflowError, http.client.HTTPException) as exc:
        reason = getattr(exc, "reason", exc)
        raise CurldiffError(
            "request failed: %s (check that the server is running and the URL is reachable)" % reason,
            "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --timeout 30",
        ) from exc

    try:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise CurldiffError("response body exceeds %d bytes" % MAX_RESPONSE_BYTES, REPLAY_HINT)
        status = getattr(response, "status", None)
        if status is None:
            status = response.getcode()
        headers = response.headers or {}
        content_type = headers.get("Content-Type", "")
        text = _decode_body(raw, headers)
    except CurldiffError:
        raise
    except (OSError, ValueError, http.client.HTTPException) as exc:
        raise CurldiffError(
            "request failed: %s" % exc,
            "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --timeout 30",
        ) from exc
    finally:
        response.close()

    parsed = loads_strict(
        text,
        "response",
        REPLAY_HINT,
        invalid_template="{source} is not valid JSON: {error} (curldiff diffs JSON responses only)",
    )
    return {"status": status, "content_type": content_type, "body": parsed}


def _save_baseline(path, label, request_spec, fetched):
    payload = {
        "meta": {
            "label": label,
            "method": request_spec["method"],
            "url": request_spec["url"],
            "saved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "http_status": fetched["status"],
            "content_type": fetched["content_type"],
        },
        "body": fetched["body"],
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dumps_strict(payload, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise CurldiffError(
            "cannot save baseline %s: %s" % (path, exc),
            "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --save",
        ) from exc


def _load_baseline(path):
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise CurldiffError(
            "cannot read baseline %s: %s" % (path, exc),
            "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --save",
        ) from exc
    payload = loads_strict(
        raw,
        str(path),
        "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --save",
        invalid_template="baseline {source} is not valid JSON: {error}",
    )
    if not isinstance(payload, dict) or "body" not in payload:
        raise CurldiffError(
            "baseline %s is missing its 'body' field" % path,
            "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users --save",
        )
    return payload["body"]


def _validate_timeout(timeout):
    """Return a positive finite timeout that the platform socket can accept."""
    try:
        timeout = float(timeout)
    except (TypeError, ValueError) as exc:
        raise CurldiffError("timeout must be a number", TIMEOUT_HINT) from exc
    if not math.isfinite(timeout):
        raise CurldiffError("timeout must be a finite number", TIMEOUT_HINT)
    if timeout <= 0:
        raise CurldiffError("timeout must be greater than zero", TIMEOUT_HINT)
    try:
        probe = socket.socket()
    except OSError:
        # Cannot probe; a too-large value is caught around the request below.
        return timeout
    try:
        probe.settimeout(timeout)
    except (OverflowError, ValueError, OSError) as exc:
        raise CurldiffError(
            "timeout is too large for this platform: %s" % timeout,
            TIMEOUT_HINT,
        ) from exc
    finally:
        probe.close()
    return timeout


def replay_request_detailed(
    curl_command,
    label=None,
    ignore=None,
    save=False,
    timeout=DEFAULT_TIMEOUT,
    baseline_dir=None,
    include_stats=True,
):
    """Like :func:`replay_request`, but also return human-readable stats.

    Returns ``(result, stats)`` where ``stats`` has ``method``, ``url``,
    ``fields_compared`` (distinct leaf locations across the filtered
    comparison trees, or leaf values when saving a baseline) and ``ignored``
    (unique removed field locations across both sides). Locations are keyed by
    their path segment tuples so colliding dotted display paths stay distinct.

    ``include_stats=False`` skips all counter work, so machine-output paths
    never fail on calculations they do not print.
    """
    request_spec = parse_curl(curl_command)
    timeout = _validate_timeout(timeout)

    if label is None:
        label = default_label(request_spec["method"], request_spec["url"])
    else:
        _validate_label(label)

    directory = Path(baseline_dir) if baseline_dir is not None else Path(".curldiff") / "baselines"
    path = directory / ("%s.json" % label)

    fetched = _fetch_json(request_spec, timeout)
    stats = {
        "method": request_spec["method"],
        "url": request_spec["url"],
        "fields_compared": None,
        "ignored": 0,
    }

    if save or not path.exists():
        _save_baseline(path, label, request_spec, fetched)
        if include_stats:
            stats["fields_compared"] = count_fields(fetched["body"])
        return {"status": 0, "baseline_saved": True, "label": label, "path": str(path)}, stats

    baseline_body = _load_baseline(path)
    before = apply_ignores(baseline_body, ignore)
    after = apply_ignores(fetched["body"], ignore)
    entries = structural_diff(before, after)
    if include_stats:
        stats["fields_compared"] = count_compared_fields(before, after)
        stats["ignored"] = count_ignored_fields_both(baseline_body, fetched["body"], ignore)
    return {"status": 1 if entries else 0, "diff": entries}, stats


def replay_request(curl_command, label=None, ignore=None, save=False, timeout=DEFAULT_TIMEOUT, baseline_dir=None):
    """Execute ``curl_command`` and save or diff against its baseline.

    Returns ``{"status": 0, "baseline_saved": True, ...}`` when a baseline is
    written, or ``{"status": 0|1, "diff": [...]}`` when comparing.
    """
    result, _stats = replay_request_detailed(
        curl_command,
        label=label,
        ignore=ignore,
        save=save,
        timeout=timeout,
        baseline_dir=baseline_dir,
        include_stats=False,
    )
    return result
