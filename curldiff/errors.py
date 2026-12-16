"""Shared exception type for expected, user-facing failures."""


class CurldiffError(Exception):
    """An error that the CLI reports and turns into exit code 2.

    ``hint`` is an optional runnable next step printed after the diagnostic.
    """

    def __init__(self, message, hint=None):
        super().__init__(message)
        self.message = str(message)
        self.hint = hint

    def __str__(self):
        return self.message
