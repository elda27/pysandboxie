"""pysandboxie — Sandboxie wrapper for Python and LLM workloads."""

from pysandboxie import presets
from pysandboxie.exceptions import (
    CommandNotAllowedError,
    OutputLimitExceededError,
    PathEscapeError,
    PySandboxieError,
    ReparsePointDetectedError,
    SandboxieNotFoundError,
    SandboxTimeoutError,
)
from pysandboxie.policy import BoxConfig
from pysandboxie.sandbox import Sandbox, Workspace
from pysandboxie.types import FileEntry, FolderMount, Limits, RunResult

__all__ = [
    # Public API
    "Sandbox",
    "Workspace",
    "presets",
    # Policy / Types
    "BoxConfig",
    "FileEntry",
    "FolderMount",
    "Limits",
    "RunResult",
    # Exceptions
    "CommandNotAllowedError",
    "OutputLimitExceededError",
    "PathEscapeError",
    "PySandboxieError",
    "ReparsePointDetectedError",
    "SandboxieNotFoundError",
    "SandboxTimeoutError",
]


def main() -> None:
    print("Hello from pysandboxie!")
