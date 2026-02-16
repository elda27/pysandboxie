"""SandboxieController — manage Sandboxie boxes via SbieIni.exe."""

import shutil
import subprocess
from pathlib import Path

from pysandboxie.cli import run_subprocess
from pysandboxie.exceptions import SandboxieNotFoundError
from pysandboxie.policy import BoxConfig

# Well-known default install locations for Sandboxie-Plus / Classic.
_CANDIDATE_DIRS: list[Path] = [
    Path(r"C:\Program Files\Sandboxie-Plus"),
    Path(r"C:\Program Files\Sandboxie"),
]


def _find_executable(name: str) -> Path:
    """Locate a Sandboxie executable by name.

    Searches ``PATH`` first, then falls back to well-known directories.

    Args:
        name: Executable file name (e.g. ``"Start.exe"``).

    Returns:
        Absolute path to the executable.

    Raises:
        SandboxieNotFoundError: If the executable cannot be found.
    """
    found = shutil.which(name)
    if found:
        return Path(found)
    for d in _CANDIDATE_DIRS:
        candidate = d / name
        if candidate.is_file():
            return candidate
    raise SandboxieNotFoundError(
        f"Cannot find {name}. "
        "Ensure Sandboxie is installed and its directory is on PATH."
    )


class SandboxieController:
    """Manage Sandboxie sandbox boxes using ``SbieIni.exe``.

    Args:
        sbie_ini_exe: Explicit path to ``SbieIni.exe``.
            If ``None``, the tool is auto-detected.
    """

    def __init__(self, sbie_ini_exe: str | Path | None = None) -> None:
        if sbie_ini_exe is not None:
            self._sbie_ini = Path(sbie_ini_exe)
        else:
            self._sbie_ini = _find_executable("SbieIni.exe")

    # -- public API ----------------------------------------------------------

    def ensure_box(self, box: str) -> None:
        """Create the box if it does not already exist.

        Internally this sets a harmless key (``Enabled=y``) which causes
        ``SbieIni.exe`` to create the section.

        Args:
            box: Sandboxie box name.
        """
        self._set(box, "Enabled", "y")

    def delete_box(self, box: str) -> None:
        """Delete the entire configuration section for *box*.

        Args:
            box: Sandboxie box name.
        """
        self._run_ini(["delete", box])

    def apply_box_config(self, box: str, cfg: BoxConfig) -> None:
        """Apply a :class:`BoxConfig` to *box*.

        Existing file-path settings for the box are cleared first so the
        resulting configuration matches *cfg* exactly.

        Args:
            box: Sandboxie box name.
            cfg: Desired configuration.
        """
        # Clear previous path settings
        for key in ("ClosedFilePath", "ReadFilePath", "OpenFilePath"):
            try:
                self._delete_key(box, key)
            except subprocess.CalledProcessError:
                pass  # key may not exist — that's fine

        # Write new lines
        for line in cfg.to_ini_lines():
            key, _, value = line.partition("=")
            self._set(box, key, value)

    # -- internals -----------------------------------------------------------

    def _set(self, box: str, key: str, value: str) -> None:
        self._run_ini(["set", box, key, value])

    def _delete_key(self, box: str, key: str) -> None:
        self._run_ini(["delete", box, key])

    def _run_ini(self, args: list[str]) -> None:
        run_subprocess(
            [str(self._sbie_ini), *args],
            capture_output=True,
            check=True,
        )
