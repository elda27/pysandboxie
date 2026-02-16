"""PathGuard — prevent directory traversal escapes."""

from pathlib import Path, PurePosixPath, PureWindowsPath

from pysandboxie.exceptions import PathEscapeError


def validate_relpath(relpath: str) -> str:
    """Ensure *relpath* is a safe relative path (no ``..``, no absolute prefix).

    Args:
        relpath: The path to validate.

    Returns:
        Normalised relative path string.

    Raises:
        PathEscapeError: If the path is absolute or contains ``..`` components.
    """
    # Reject absolute paths (both Windows and POSIX style)
    if PureWindowsPath(relpath).is_absolute() or PurePosixPath(relpath).is_absolute():
        raise PathEscapeError(f"Absolute path not allowed: {relpath}")

    parts = Path(relpath).parts
    if ".." in parts:
        raise PathEscapeError(f"Path traversal (..) not allowed: {relpath}")

    return str(Path(relpath))


def resolve_within(root: Path, relpath: str) -> Path:
    """Resolve *relpath* under *root* and confirm it stays within *root*.

    Args:
        root: The workspace root directory.
        relpath: A relative path to resolve under *root*.

    Returns:
        The resolved absolute ``Path``.

    Raises:
        PathEscapeError: If the resolved path escapes *root*.
    """
    validate_relpath(relpath)
    resolved = (root / relpath).resolve()
    root_resolved = root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError:
        raise PathEscapeError(f"Resolved path {resolved} escapes root {root_resolved}")
    return resolved
