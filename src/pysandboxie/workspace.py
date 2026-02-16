"""Workspace directory management — tear down sandboxed work directories."""

import shutil
from pathlib import Path

# Default root under which workspaces are created.
DEFAULT_SANDBOX_ROOT = Path(r"C:\sandbox")


def destroy_workspace_dirs(root: Path) -> None:
    """Remove the workspace directory tree.

    Args:
        root: Workspace root directory to delete.
    """
    if root.exists():
        shutil.rmtree(root)
