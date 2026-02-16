"""pysandboxie exceptions."""


class PySandboxieError(Exception):
    """Base exception for pysandboxie."""


class PathEscapeError(PySandboxieError):
    """Raised when a resolved path escapes the workspace root."""


class ReparsePointDetectedError(PySandboxieError):
    """Raised when a symlink, junction, or reparse point is found in the workspace."""


class CommandNotAllowedError(PySandboxieError):
    """Raised when the requested op or arguments are not in the allowlist."""


class SandboxTimeoutError(PySandboxieError):
    """Raised when execution exceeds the timeout."""


class OutputLimitExceededError(PySandboxieError):
    """Raised when captured output exceeds the configured limit."""


class SandboxieNotFoundError(PySandboxieError):
    """Raised when Sandboxie executables (Start.exe / SbieIni.exe) are not found."""
