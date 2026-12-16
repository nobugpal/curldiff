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


def apply_ignores(value, ignore):
    """Remove ignored object fields from a parsed JSON value.

    An ignore item without a dot matches any object key with that name.  An
    item containing a dot or array index matches an exact dotted path from the
    root (for example ``data.meta.ts`` or ``items[0].id``).
    """
    ignores = parse_ignore_list(ignore)
    if not ignores:
        return value

    final_keys = set()
    exact_paths = set()
    for item in ignores:
        if "." in item or "[" in item or "]" in item:
            exact_paths.add(item)
        else:
            final_keys.add(item)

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


def _format_entry(entry, color=False):
    kind = entry["type"]
    path = _escape_text(entry["path"] or "$")
    if kind == "added":
        line = "added %s: %s" % (path, _dump(entry["value"]))
    elif kind == "removed":
        line = "removed %s: %s" % (path, _dump(entry["value"]))
    elif kind == "type_changed":
        line = "type_changed %s: %s -> %s" % (path, entry["from_type"], entry["to_type"])
    elif kind == "value_changed":
        line = "value_changed %s: %s -> %s" % (path, _dump(entry["from"]), _dump(entry["to"]))
    else:
        line = _dump(entry)
    if color and kind in _TYPE_COLORS:
        return "%s%s%s" % (_TYPE_COLORS[kind], line, ANSI_RESET)
    return line


def render_diff(entries, output_format="text", color=False):
    """Render diff entries as either text lines or a JSON array."""
    if output_format == "json":
        return json.dumps(entries, indent=2)
    if not entries:
        return "no differences"
    return "\n".join(_format_entry(entry, color=color) for entry in entries)
