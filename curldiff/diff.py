"""Structural JSON diffing, ignore handling, and text rendering."""

import json


def json_type(value):
    """Return the JSON type name for a Python value."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _join_key(path, key):
    return "%s.%s" % (path, key) if path else str(key)


def _join_index(path, index):
    return "%s[%d]" % (path, index)


def structural_diff(before, after):
    """Compare two parsed JSON values and return typed, path-sorted entries."""
    entries = []
    _walk(before, after, "", entries)
    entries.sort(key=lambda entry: entry["path"])
    return entries


def _walk(before, after, path, entries):
    before_type = json_type(before)
    after_type = json_type(after)

    if before_type != after_type:
        entries.append({
            "type": "type_changed",
            "path": path,
            "from_type": before_type,
            "to_type": after_type,
        })
        return

    if before_type == "object":
        for key in before:
            if key not in after:
                entries.append({
                    "type": "removed",
                    "path": _join_key(path, key),
                    "value": before[key],
                })
        for key in after:
            child_path = _join_key(path, key)
            if key not in before:
                entries.append({
                    "type": "added",
                    "path": child_path,
                    "value": after[key],
                })
            else:
                _walk(before[key], after[key], child_path, entries)
        return

    if before_type == "array":
        # Arrays compare index-wise; LCS alignment is future work.
        common = min(len(before), len(after))
        for index in range(common):
            _walk(before[index], after[index], _join_index(path, index), entries)
        for index in range(common, len(before)):
            entries.append({
                "type": "removed",
                "path": _join_index(path, index),
                "value": before[index],
            })
        for index in range(common, len(after)):
            entries.append({
                "type": "added",
                "path": _join_index(path, index),
                "value": after[index],
            })
        return

    # Scalars: null, boolean, number, string.
    if before != after:
        entries.append({
            "type": "value_changed",
            "path": path,
            "from": before,
            "to": after,
        })


def parse_ignore_list(ignore):
    """Accept None, a comma-separated string, or a list of strings."""
    if ignore is None:
        return []
    chunks = [ignore] if isinstance(ignore, str) else list(ignore)
    items = []
    for chunk in chunks:
        for part in str(chunk).split(","):
            part = part.strip()
            if part:
                items.append(part)
    return items


def _ignore_sets(ignore):
    ignores = parse_ignore_list(ignore)
    if not ignores:
        return set(), set()
    final_keys = set()
    exact_paths = set()
    for item in ignores:
        if "." in item or "[" in item or "]" in item:
            exact_paths.add(item)
        else:
            final_keys.add(item)
    return final_keys, exact_paths


def apply_ignores(value, ignore):
    """Remove ignored object fields from a parsed JSON value.

    An ignore item without a dot matches any object key with that name.  An
    item containing a dot or array index matches an exact dotted path from the
    root (for example ``data.meta.ts`` or ``items[0].id``).
    """
    final_keys, exact_paths = _ignore_sets(ignore)
    if not final_keys and not exact_paths:
        return value

    def walk(node, path):
        if isinstance(node, dict):
            cleaned = {}
            for key, child in node.items():
                key_text = str(key)
                child_path = _join_key(path, key_text)
                if key_text in final_keys or child_path in exact_paths:
                    continue
                cleaned[key] = walk(child, child_path)
            return cleaned
        if isinstance(node, list):
            return [walk(child, _join_index(path, index)) for index, child in enumerate(node)]
        return node

    return walk(value, "")


def count_ignored_fields(value, ignore):
    """Count object fields that ``apply_ignores`` removes from ``value``."""
    final_keys, exact_paths = _ignore_sets(ignore)
    if not final_keys and not exact_paths:
        return 0

    def walk(node, path):
        if isinstance(node, dict):
            total = 0
            for key, child in node.items():
                key_text = str(key)
                child_path = _join_key(path, key_text)
                if key_text in final_keys or child_path in exact_paths:
                    total += 1
                else:
                    total += walk(child, child_path)
            return total
        if isinstance(node, list):
            return sum(walk(child, _join_index(path, index)) for index, child in enumerate(node))
        return 0

    return walk(value, "")


def count_fields(value):
    """Count leaf JSON values (scalars) in a parsed document."""
    if isinstance(value, dict):
        return sum(count_fields(child) for child in value.values())
    if isinstance(value, list):
        return sum(count_fields(child) for child in value)
    return 1


def summarize_entries(entries):
    """Return per-type change counts for diff entries."""
    counts = {"added": 0, "removed": 0, "value_changed": 0, "type_changed": 0}
    for entry in entries:
        kind = entry.get("type") if isinstance(entry, dict) else None
        if kind in counts:
            counts[kind] += 1
    return counts


def _dump(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True)


def _escape_text(text):
    """Escape control/non-printable characters so paths cannot emit ANSI."""
    parts = []
    for char in text:
        if char.isprintable():
            parts.append(char)
        else:
            parts.append(char.encode("unicode_escape").decode("ascii"))
    return "".join(parts)


ANSI_RESET = "\x1b[0m"
_TYPE_COLORS = {
    "added": "\x1b[32m",       # green
    "removed": "\x1b[31m",     # red
    "type_changed": "\x1b[33m",  # yellow
    "value_changed": "\x1b[33m",  # yellow
}
_STATUS_COLORS = {
    "ok": "\x1b[32m",     # green
    "warn": "\x1b[33m",   # yellow
    "err": "\x1b[31m",    # red
}
UNICODE_ICONS = {
    "ok": "✔",        # ✔
    "warn": "⚠",      # ⚠
    "err": "✖",       # ✖
    "add": "✚",       # ✚
    "remove": "✖",    # ✖
    "change": "~",
    "type": "!",
    "sep": "·",
}
ASCII_ICONS = {
    "ok": "[OK]",
    "warn": "[!]",
    "err": "[x]",
    "add": "+",
    "remove": "-",
    "change": "~",
    "type": "!",
    "sep": "|",
}
_ENTRY_ICON_KEYS = {
    "added": "add",
    "removed": "remove",
    "value_changed": "change",
    "type_changed": "type",
}


def icons_for_encoding(encoding):
    """Pick Unicode status icons when ``encoding`` can represent them."""
    if not encoding:
        return dict(ASCII_ICONS)

    def encodable(char):
        try:
            char.encode(encoding)
            return True
        except (UnicodeEncodeError, LookupError):
            return False

    if all(encodable(UNICODE_ICONS[key]) for key in ("ok", "warn", "err", "add")):
        return dict(UNICODE_ICONS)
    return dict(ASCII_ICONS)


def _paint(color, status, text):
    if not color:
        return text
    code = _STATUS_COLORS.get(status)
    return "%s%s%s" % (code, text, ANSI_RESET) if code else text


def _format_entry(entry, color=False, icons=None):
    icons = icons or UNICODE_ICONS
    kind = entry["type"]
    path = _escape_text(entry["path"] or "$")
    if kind == "added":
        text = "added %s: %s" % (path, _dump(entry["value"]))
    elif kind == "removed":
        text = "removed %s: %s" % (path, _dump(entry["value"]))
    elif kind == "type_changed":
        text = "type_changed %s: %s -> %s" % (path, entry["from_type"], entry["to_type"])
    elif kind == "value_changed":
        text = "value_changed %s: %s -> %s" % (path, _dump(entry["from"]), _dump(entry["to"]))
    else:
        text = _dump(entry)
    icon = icons.get(_ENTRY_ICON_KEYS.get(kind, ""), "")
    if icon:
        text = "%s %s" % (icon, text)
    if color and kind in _TYPE_COLORS:
        text = "%s%s%s" % (_TYPE_COLORS[kind], text, ANSI_RESET)
    return "  %s" % text


def _meta(elapsed_ms, fields_compared, ignored, compared=True, sep="·"):
    parts = []
    if elapsed_ms is not None:
        parts.append("%d ms" % int(round(elapsed_ms)))
    if fields_compared is not None:
        unit = "field" if fields_compared == 1 else "fields"
        parts.append("%d %s%s" % (fields_compared, unit, " compared" if compared else ""))
    if ignored:
        parts.append("%d ignored" % ignored)
    if not parts:
        return ""
    if len(parts) >= 2 and parts[0].endswith(" ms"):
        return "  (%s, %s)" % (parts[0], (" %s " % sep).join(parts[1:]))
    return "  (%s)" % (" %s " % sep).join(parts)


def render_baseline_saved(method, url, elapsed_ms=None, fields_compared=None, color=False, icons=None):
    """Render the human-readable 'baseline saved' confirmation."""
    icons = icons or UNICODE_ICONS
    line = "%s baseline saved  %s %s%s" % (
        _paint(color, "ok", icons["ok"]),
        _escape_text(str(method)),
        _escape_text(str(url)),
        _meta(elapsed_ms, fields_compared, 0, compared=False, sep=icons.get("sep", "·")),
    )
    return line


def render_no_differences(elapsed_ms=None, fields_compared=None, ignored=0, color=False, icons=None):
    """Render the human-readable 'no differences' confirmation."""
    icons = icons or UNICODE_ICONS
    return "%s no differences%s" % (
        _paint(color, "ok", icons["ok"]),
        _meta(elapsed_ms, fields_compared, ignored, sep=icons.get("sep", "·")),
    )


def render_diff_report(entries, elapsed_ms=None, fields_compared=None, ignored=0, color=False, icons=None):
    """Render a full human-readable diff: status header, rows, and summary panel."""
    icons = icons or UNICODE_ICONS
    counts = summarize_entries(entries)
    if not entries:
        return render_no_differences(elapsed_ms, fields_compared, ignored, color=color, icons=icons)
    header = "%s %d difference%s%s" % (
        _paint(color, "warn", icons["warn"]),
        len(entries),
        "" if len(entries) == 1 else "s",
        _meta(elapsed_ms, fields_compared, ignored, sep=icons.get("sep", "·")),
    )
    lines = [header]
    lines.extend(_format_entry(entry, color=color, icons=icons) for entry in entries)
    summary = [
        "%d added" % counts["added"],
        "%d removed" % counts["removed"],
        "%d value_changed" % counts["value_changed"],
        "%d type_changed" % counts["type_changed"],
        "%d ignored" % ignored,
    ]
    if elapsed_ms is not None:
        summary.append("%d ms" % int(round(elapsed_ms)))
    lines.append("  summary: %s" % (" %s " % icons.get("sep", "·")).join(summary))
    return "\n".join(lines)


def render_parse_summary(request, elapsed_ms=None, color=False, icons=None):
    """Render the human-readable one-line summary of a parsed request."""
    icons = icons or UNICODE_ICONS
    parts = []
    if len(request.get("headers", {})) is not None:
        count = len(request.get("headers", {}))
        parts.append("%d header%s" % (count, "" if count == 1 else "s"))
    if "body" in request:
        size = len(request["body"].encode("utf-8"))
        parts.append("%d-byte body" % size)
    if elapsed_ms is not None:
        parts.append("%d ms" % int(round(elapsed_ms)))
    suffix = "  (%s)" % ", ".join(parts) if parts else ""
    return "%s parsed %s %s%s" % (
        _paint(color, "ok", icons["ok"]),
        _escape_text(str(request.get("method", ""))),
        _escape_text(str(request.get("url", ""))),
        suffix,
    )


def render_diff(entries, output_format="text", color=False, icons=None):
    """Render diff entries as either text lines or a JSON array."""
    if output_format == "json":
        return json.dumps(entries, indent=2)
    icons = icons or UNICODE_ICONS
    if not entries:
        return render_no_differences(color=color, icons=icons)
    return "\n".join(_format_entry(entry, color=color, icons=icons) for entry in entries)
