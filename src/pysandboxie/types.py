"""Core types for pysandboxie."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class FolderMount:
    """Declares a subdirectory inside a workspace and its access level.

    Attributes:
        name: Directory name (e.g. ``"input"``, ``"work"``, ``"output"``).
        access: ``"read"`` for read-only, ``"write"`` for read-write.
    """

    name: str
    access: Literal["read", "write"] = "write"


@dataclass(frozen=True)
class Limits:
    """Resource limits applied to a sandbox execution.

    Attributes:
        max_stdout_bytes: Maximum bytes captured from stdout.
        max_stderr_bytes: Maximum bytes captured from stderr.
        max_memory_bytes: Maximum memory allowed (via Job Object), ``None`` = unlimited.
        max_processes: Maximum child processes, ``None`` = unlimited.
    """

    max_stdout_bytes: int = 1_000_000
    max_stderr_bytes: int = 1_000_000
    max_memory_bytes: int | None = None
    max_processes: int | None = None


@dataclass(frozen=True)
class RunResult:
    """Result of a sandboxed execution.

    Attributes:
        returncode: Exit code of the child process.
        stdout: Captured standard output (decoded).
        stderr: Captured standard error (decoded).
        timed_out: ``True`` if the execution was killed due to timeout.
    """

    returncode: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


@dataclass(frozen=True)
class FileEntry:
    """An entry returned by :meth:`Workspace.list_files`.

    Attributes:
        relpath: Path relative to the workspace root.
        size: File size in bytes.
        is_dir: Whether the entry is a directory.
    """

    relpath: str
    size: int
    is_dir: bool
