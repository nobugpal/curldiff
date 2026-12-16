"""Command-line interface for curldiff."""

import argparse
import json
import os
import sys

from . import __version__
from .curl_parse import parse_curl
from .diff import apply_ignores, render_diff, structural_diff
from .errors import CurldiffError
from .replay import replay_request
from .serve import serve


def _load_json_file(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:
            return json.load(handle)
    except OSError as exc:
        raise CurldiffError("cannot read %s: %s" % (path, exc)) from exc
    except ValueError as exc:
        raise CurldiffError("invalid JSON in %s: %s" % (path, exc)) from exc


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


def _add_output_options(parser):
    parser.add_argument("--json", action="store_true", help="print structured JSON output")
    colors = parser.add_mutually_exclusive_group()
    colors.add_argument("--color", action="store_true", help="force ANSI colors in text output")
    colors.add_argument("--no-color", action="store_true", help="disable ANSI colors in text output")


def _cmd_parse(args):
    request = parse_curl(args.curl)
    print(json.dumps(request, indent=2))
    return 0


def _cmd_replay(args):
    result = replay_request(
        args.curl,
        label=args.label,
        ignore=args.ignore,
        save=args.save,
        timeout=args.timeout,
    )
    if _output_format(args) == "json":
        print(json.dumps(result, indent=2))
    elif result.get("baseline_saved"):
        print("baseline saved")
    else:
        print(render_diff(result.get("diff", []), "text", color=_use_color(args)))
    return result["status"]


def _cmd_diff(args):
    before = _load_json_file(args.a)
    after = _load_json_file(args.b)
    entries = structural_diff(apply_ignores(before, args.ignore), apply_ignores(after, args.ignore))
    print(render_diff(entries, _output_format(args), color=_use_color(args)))
    return 1 if entries else 0


def _cmd_serve(args):
    return serve(args.host, args.port)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="curldiff",
        description="Replay a curl command and see exactly which JSON fields changed.",
        epilog="Run 'curldiff <command> --help' for command-specific options.",
    )
    parser.add_argument("--version", action="version", version="curldiff %s" % __version__)
    subcommands = parser.add_subparsers(dest="command", required=True)

    parse_parser = subcommands.add_parser(
        "parse",
        help="parse a curl command into a request",
        description="Parse a curl command string into {method, url, headers, body} JSON.",
    )
    parse_parser.add_argument("-c", "--curl", dest="curl", required=True, help="curl command string")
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
    serve_parser.add_argument("--host", default="127.0.0.1", help="loopback host to bind")
    serve_parser.add_argument("--port", type=int, default=8765, help="port to bind")
    serve_parser.set_defaults(func=_cmd_serve)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except CurldiffError as exc:
        print("curldiff: %s" % exc, file=sys.stderr)
        return 2
