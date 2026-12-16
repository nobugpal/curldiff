"""Shared exception type for expected, user-facing failures."""


class CurldiffError(Exception):
    """An error that the CLI should report and turn into exit code 2."""
