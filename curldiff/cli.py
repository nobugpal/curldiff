"""Command-line interface for curldiff."""

import argparse
import os
import sys
import time

from . import __version__
from .curl_parse import parse_curl
from .diff import (
    apply_ignores,
    count_compared_fields,
    count_ignored_fields_both,
    icons_for_encoding,
    render_baseline_saved,
    render_diff,
    render_diff_report,
    render_parse_summary,
    structural_diff,
)
from .errors import CurldiffError
from .jsonutil import dumps_strict, loads_strict
from .replay import replay_request, replay_request_detailed
from .serve import serve

_REPLAY_EXAMPLE = "curldiff replay -c \"curl 'http://localhost:3000/api/users/1'\" --label users"

_NO_ARGS_TEXT = """curldiff %s — replay a curl command and see exactly which JSON fields changed.

No login. No cloud. Zero collection setup.

Examples:
  curldiff parse -c "curl 'http://localhost:3000/api/users/1'"
  curldiff replay -c "curl 'http://localhost:3000/api/users/1'" --label users
  curldiff serve
  curldiff diff baseline.json current.json

Run 'curldiff --help' for all commands and options.
Try: curldiff --help""" % __version__


def _stream_encoding(stream):
    return getattr(stream, "encoding", None) or "utf-8"


def _write(text, stream):
    """Write text to ``stream`` without ever raising UnicodeEncodeError."""
    try:
        stream.write(text)
    except UnicodeEncodeError:
        encoding = _stream_encoding(stream)
        stream.write(text.encode(encoding, "backslashreplace").decode(encoding))


def _write_line(text, stream):
    _write(text + "\n", stream)


def _stderr_error_marker():
    return icons_for_encoding(_stream_encoding(sys.stderr))["err"]


def _report_error(exc, stream=None):
    stream = sys.stderr if stream is None else stream
    _write_line("%s curldiff: %s" % (_stderr_error_marker(), exc), stream)
    hint = getattr(exc, "hint", None) or "curldiff --help"
    _write_line("Try: %s" % hint, stream)


class _FriendlyParser(argparse.ArgumentParser):
    """Argument parser that prints a concrete example command on errors."""

    example = _REPLAY_EXAMPLE

    def error(self, message):
        _write_line("%s curldiff: error: %s" % (_stderr_error_marker(), message), sys.stderr)
        _write_line("Try: %s" % (self.example or "curldiff --help"), sys.stderr)
        _write_line("Run '%s --help' for all options." % self.prog, sys.stderr)
        self.exit(2)


def _load_json_file(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise CurldiffError(
            "cannot read %s: %s" % (path, exc),
            "curldiff diff baseline.json current.json",
        ) from exc
    return loads_strict(
        text,
        str(path),
        "curldiff diff baseline.json current.json",
        invalid_template="invalid JSON in {source}: {error}",
    )


def _enable_windows_ansi():
    """Enable virtual-terminal processing for a Windows console.

    Returns False only when stdout is a native console that could not be
    switched to VT mode. A TTY that is not a native console (for example an
    MSYS/mintty pty) already understands ANSI, so it returns True.
    """
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return True
        if mode.value & 0x0004:
            return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return True


def _use_color(args, stream=None):
    """Return True when text output should carry ANSI color codes."""
    stream = sys.stdout if stream is None else stream
    if getattr(args, "no_color", False):
        return False
    try:
        is_tty = bool(stream.isatty())
    except (AttributeError, ValueError):
        is_tty = False
    if getattr(args, "color", False):
        if is_tty and sys.platform == "win32":
            _enable_windows_ansi()
        return True
    if os.environ.get("NO_COLOR"):
        return False
    if not is_tty:
        return False
    if sys.platform == "win32":
        return _enable_windows_ansi()
    return True


def _output_format(args):
    if getattr(args, "json", False):
        return "json"
    return getattr(args, "format", "text")


def _stdout_icons():
    return icons_for_encoding(_stream_encoding(sys.stdout))


def _add_output_options(parser):
    parser.add_argument("--json", action="store_true", help="print structured JSON output")
    colors = parser.add_mutually_exclusive_group()
    colors.add_argument("--color", action="store_true", help="force ANSI colors in text output")
    colors.add_argument("--no-color", action="store_true", help="disable ANSI colors in text output")


def _cmd_parse(args):
    started = time.perf_counter()
    request = parse_curl(args.curl)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    if _output_format(args) == "json":
        _write_line(dumps_strict(request, indent=2), sys.stdout)
    else:
        _write_line(
            render_parse_summary(
                request,
                elapsed_ms=elapsed_ms,
                color=_use_color(args),
                icons=_stdout_icons(),
            ),
            sys.stdout,
        )
    return 0


def _cmd_replay(args):
    started = time.perf_counter()
    if _output_format(args) == "json":
        result = replay_request(
            args.curl,
            label=args.label,
            ignore=args.ignore,
            save=args.save,
            timeout=args.timeout,
        )
        _write_line(dumps_strict(result, indent=2), sys.stdout)
        return result["status"]
    result, stats = replay_request_detailed(
        args.curl,
        label=args.label,
        ignore=args.ignore,
        save=args.save,
        timeout=args.timeout,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    color = _use_color(args)
    icons = _stdout_icons()
    if result.get("baseline_saved"):
        _write_line(
            render_baseline_saved(
                stats["method"],
                stats["url"],
                elapsed_ms=elapsed_ms,
                fields_compared=stats["fields_compared"],
                color=color,
                icons=icons,
            ),
            sys.stdout,
        )
    else:
        _write_line(
            render_diff_report(
                result.get("diff", []),
                elapsed_ms=elapsed_ms,
                fields_compared=stats["fields_compared"],
                ignored=stats["ignored"],
                color=color,
                icons=icons,
            ),
            sys.stdout,
        )
    return result["status"]


def _cmd_diff(args):
    started = time.perf_counter()
    before_raw = _load_json_file(args.a)
    after_raw = _load_json_file(args.b)
    before = apply_ignores(before_raw, args.ignore)
    after = apply_ignores(after_raw, args.ignore)
    entries = structural_diff(before, after)
    if _output_format(args) == "json":
        _write_line(render_diff(entries, "json"), sys.stdout)
        return 1 if entries else 0
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    ignored = count_ignored_fields_both(before_raw, after_raw, args.ignore)
    _write_line(
        render_diff_report(
            entries,
            elapsed_ms=elapsed_ms,
            fields_compared=count_compared_fields(before, after),
            ignored=ignored,
            color=_use_color(args),
            icons=_stdout_icons(),
        ),
        sys.stdout,
    )
    return 1 if entries else 0


def _cmd_serve(args):
    return serve(args.host, args.port)


def build_parser():
    parser = _FriendlyParser(
        prog="curldiff",
        description="Replay a curl command and see exactly which JSON fields changed.",
        epilog="Run 'curldiff <command> --help' for command-specific options.",
    )
    parser.example = _REPLAY_EXAMPLE
    parser.add_argument("--version", action="version", version="curldiff %s" % __version__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    parse_parser = subcommands.add_parser(
        "parse",
        help="parse a curl command into a request",
        description="Parse a curl command string into {method, url, headers, body} JSON (default) or a one-line summary (--format text).",
    )
    parse_parser.example = "curldiff parse -c \"curl 'http://localhost:3000/api/users/1'\""
    parse_parser.add_argument("-c", "--curl", dest="curl", required=True, help="curl command string")
    parse_parser.add_argument("--format", choices=("text", "json"), default="json", help="output format (default: json)")
    _add_output_options(parse_parser)
    parse_parser.set_defaults(func=_cmd_parse)

    replay_parser = subcommands.add_parser(
        "replay",
        help="replay a curl command against a saved baseline",
        description=(
            "Execute a curl command; save the response as a baseline the first time, "
            "then structurally diff later responses against it."
        ),
    )
    replay_parser.example = _REPLAY_EXAMPLE
    replay_parser.add_argument("-c", "--curl", dest="curl", required=True, help="curl command string")
    replay_parser.add_argument("--label", default=None, help="baseline name (default: slug of METHOD url)")
    replay_parser.add_argument("--ignore", default="", help="comma-separated field names or dotted paths")
    replay_parser.add_argument("--save", action="store_true", help="overwrite the baseline with this response")
    replay_parser.add_argument("--timeout", type=float, default=30.0, help="request timeout in seconds")
    replay_parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    _add_output_options(replay_parser)
    replay_parser.set_defaults(func=_cmd_replay)

    diff_parser = subcommands.add_parser(
        "diff",
        help="structurally diff two JSON files",
        description="Structurally diff two JSON files; exit 0 when equal, 1 when different, 2 on error.",
    )
    diff_parser.example = "curldiff diff baseline.json current.json"
    diff_parser.add_argument("a", help="baseline JSON file")
    diff_parser.add_argument("b", help="current JSON file")
    diff_parser.add_argument("--ignore", default="", help="comma-separated field names or dotted paths")
    diff_parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    _add_output_options(diff_parser)
    diff_parser.set_defaults(func=_cmd_diff)

    serve_parser = subcommands.add_parser(
        "serve",
        help="start the local diff UI",
        description="Start the loopback-only single-page UI for pasting curl commands and inspecting diffs.",
    )
    serve_parser.example = "curldiff serve --host 127.0.0.1 --port 8765"
    serve_parser.add_argument("--host", default="127.0.0.1", help="loopback host to bind")
    serve_parser.add_argument("--port", type=int, default=8765, help="port to bind")
    serve_parser.set_defaults(func=_cmd_serve)

    return parser


def main(argv=None):
    args_list = list(sys.argv[1:] if argv is None else argv)
    if not args_list:
        _write_line(_NO_ARGS_TEXT, sys.stderr)
        return 2
    parser = build_parser()
    try:
        args = parser.parse_args(args_list)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return args.func(args)
    except CurldiffError as exc:
        _report_error(exc)
        return 2
    except UnicodeEncodeError as exc:
        _write_line(
            "%s curldiff: cannot encode output for this terminal: %s"
            % (_stderr_error_marker(), exc),
            sys.stderr,
        )
        _write_line("Try: set PYTHONIOENCODING=utf-8", sys.stderr)
        return 2
    except Exception as exc:
        _write_line(
            "%s curldiff: unexpected error: %s" % (_stderr_error_marker(), exc),
            sys.stderr,
        )
        _write_line("Try: curldiff --help", sys.stderr)
        return 2
