"""Command-line interface for curldiff."""

import argparse
import json
import sys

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
    if args.format == "json":
        print(json.dumps(result, indent=2))
    elif result.get("baseline_saved"):
        print("baseline saved")
    else:
        print(render_diff(result.get("diff", []), "text"))
    return result["status"]


def _cmd_diff(args):
    before = _load_json_file(args.a)
    after = _load_json_file(args.b)
    entries = structural_diff(apply_ignores(before, args.ignore), apply_ignores(after, args.ignore))
    print(render_diff(entries, args.format))
    return 1 if entries else 0


def _cmd_serve(args):
    return serve(args.host, args.port)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="curldiff",
        description="Replay a curl command and see exactly which JSON fields changed.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    parse_parser = subcommands.add_parser("parse", help="parse a curl command into a request")
    parse_parser.add_argument("-c", "--curl", dest="curl", required=True, help="curl command string")
    parse_parser.add_argument("--json", action="store_true", help="print JSON (the default)")
    parse_parser.set_defaults(func=_cmd_parse)

    replay_parser = subcommands.add_parser("replay", help="replay a curl command against a saved baseline")
    replay_parser.add_argument("-c", "--curl", dest="curl", required=True, help="curl command string")
    replay_parser.add_argument("--label", default=None, help="baseline name (default: slug of METHOD url)")
    replay_parser.add_argument("--ignore", default="", help="comma-separated field names or dotted paths")
    replay_parser.add_argument("--save", action="store_true", help="overwrite the baseline with this response")
    replay_parser.add_argument("--timeout", type=float, default=30.0, help="request timeout in seconds")
    replay_parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    replay_parser.set_defaults(func=_cmd_replay)

    diff_parser = subcommands.add_parser("diff", help="structurally diff two JSON files")
    diff_parser.add_argument("a", help="baseline JSON file")
    diff_parser.add_argument("b", help="current JSON file")
    diff_parser.add_argument("--ignore", default="", help="comma-separated field names or dotted paths")
    diff_parser.add_argument("--format", choices=("text", "json"), default="text", help="output format")
    diff_parser.set_defaults(func=_cmd_diff)

    serve_parser = subcommands.add_parser("serve", help="start the local diff UI")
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
