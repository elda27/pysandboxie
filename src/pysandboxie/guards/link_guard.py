"""LinkGuard — detect symlinks, junctions, and reparse points inside a workspace."""

import os
from pathlib import Path

from pysandboxie.exceptions import ReparsePointDetectedError

# Windows reparse-point attribute flag
_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400


def _is_reparse_point(path: Path) -> bool:
    """Return ``True`` if *path* is a reparse point (symlink / junction / mount)."""
    try:
        attrs = os.stat(path, follow_symlinks=False).st_file_attributes
        return bool(attrs & _FILE_ATTRIBUTE_REPARSE_POINT)
    except (AttributeError, OSError):
        # Non-Windows or inaccessible – fall back to symlink check only
        return path.is_symlink()


def scan_reparse_points(root: Path) -> list[Path]:
    """Scan *root* recursively and return all reparse points found.

    Args:
        root: Directory to scan.

    Returns:
        List of paths that are reparse points (may be empty).
    """
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        base = Path(dirpath)
        for name in (*dirnames, *filenames):
            p = base / name
            if _is_reparse_point(p):
                found.append(p)
    return found


def assert_no_reparse_points(root: Path) -> None:
    """Raise if any reparse point exists under *root*.

    Args:
        root: Directory to scan.

    Raises:
        ReparsePointDetectedError: If any reparse point is found.
    """
    bad = scan_reparse_points(root)
    if bad:
        listing = ", ".join(str(p) for p in bad[:10])
        raise ReparsePointDetectedError(
            f"Reparse point(s) detected under {root}: {listing}"
        )
