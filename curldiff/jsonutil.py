"""Strict JSON parsing and serialization shared by the CLI, replay, and serve.

Python's ``json`` module accepts ``NaN``/``Infinity`` and parses overflowing
numbers such as ``1e400`` as ``inf``.  curldiff promises machine-parsable JSON,
so every input and output goes through this module: non-finite numbers become a
friendly :class:`CurldiffError` instead of ``Infinity`` in the output.
"""

import json
import math

from .errors import CurldiffError


class _NonFiniteNumber(ValueError):
    def __init__(self, detail):
        super().__init__(detail)
        self.detail = detail


def _reject_constant(token):
    raise _NonFiniteNumber(token)


def _path_key(path, key):
    return "%s.%s" % (path, key) if path else str(key)


def _path_index(path, index):
    return "%s[%d]" % (path, index)


def _scan_finite(value):
    stack = [(value, "")]
    while stack:
        node, path = stack.pop()
        if isinstance(node, float) and not math.isfinite(node):
            raise _NonFiniteNumber("%r at %s" % (node, path or "$"))
        if isinstance(node, dict):
            for key, child in node.items():
                stack.append((child, _path_key(path, str(key))))
        elif isinstance(node, list):
            for index, child in enumerate(node):
                stack.append((child, _path_index(path, index)))


def loads_strict(text, source, hint, invalid_template="{source} is not valid JSON: {error}"):
    """Parse JSON, rejecting NaN/Infinity literals and non-finite floats.

    ``source`` names the input in diagnostics (a path, ``response``, …), and
    ``invalid_template`` controls the syntax-error wording while preserving the
    ``{source}`` and ``{error}`` placeholders.
    """
    try:
        value = json.loads(text, parse_constant=_reject_constant)
    except _NonFiniteNumber as exc:
        raise CurldiffError(
            "unsupported non-finite number %s in %s" % (exc.detail, source),
            hint,
        ) from exc
    except ValueError as exc:
        raise CurldiffError(
            invalid_template.format(source=source, error=exc),
            hint,
        ) from exc

    try:
        _scan_finite(value)
    except _NonFiniteNumber as exc:
        raise CurldiffError(
            "unsupported non-finite number %s in %s" % (exc.detail, source),
            hint,
        ) from exc
    return value


def dumps_strict(value, hint=None, **kwargs):
    """Serialize JSON with ``allow_nan=False``; raise CurldiffError on overflow."""
    kwargs["allow_nan"] = False
    try:
        return json.dumps(value, **kwargs)
    except ValueError as exc:
        raise CurldiffError(
            "unsupported non-finite number in JSON output: %s" % exc,
            hint or "curldiff --help",
        ) from exc
    except (TypeError, RecursionError) as exc:
        raise CurldiffError(
            "cannot serialize JSON output: %s" % exc,
            hint or "curldiff --help",
        ) from exc
