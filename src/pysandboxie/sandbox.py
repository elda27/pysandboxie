"""Sandbox — unified API for safe subprocess isolation."""

from __future__ import annotations

import fnmatch
import uuid
from pathlib import Path

from pysandboxie.controller import SandboxieController
from pysandboxie.exceptions import PathEscapeError, SandboxTimeoutError
from pysandboxie.guards.argv_guard import build_argv
from pysandboxie.guards.link_guard import assert_no_reparse_points
from pysandboxie.guards.path_guard import resolve_within
from pysandboxie.policy import BoxConfig
from pysandboxie.runner import SandboxRunner
from pysandboxie.types import FileEntry, FolderMount, Limits, RunResult
from pysandboxie.workspace import (
    DEFAULT_SANDBOX_ROOT,
    destroy_workspace_dirs,
)

_DEFAULT_LIMITS = Limits()
_DEFAULT_MAX_FILE_BYTES = 200_000
_DEFAULT_MAX_LIST_ENTRIES = 500


class Sandbox:
    """Unified sandbox entry point.

    Guards every action with PathGuard, LinkGuard, ArgvGuard, and
    Sandboxie file-path restrictions via :class:`BoxConfig`.

    Args:
        preset: A :class:`~pysandboxie.policy.BoxConfig` used as the
            base configuration for each workspace's box.
        op_map: Mapping from allowed operation names to executable paths
            (e.g. ``{"python": "python.exe"}``).
        allowed_args: Per-op argument allow-list.  Each value is a list of
            :func:`fnmatch.fnmatch` patterns.
        prefix_args: Optional per-op arguments injected between the
            executable and user args.
        mounts: List of :class:`FolderMount` declaring workspace
            subdirectories and their access level.  Each mount becomes a
            Sandboxie ``ReadFilePath`` (``access="read"``) or
            ``OpenFilePath`` (``access="write"``).
        cwd: Name of the mount to use as the working directory for
            :meth:`Workspace.run`.  Must match one of *mounts*.
        sandbox_root: Root directory for workspaces.
        controller: Optional pre-built controller.
        runner: Optional pre-built runner.
    """

    def __init__(
        self,
        preset: BoxConfig | None = None,
        *,
        op_map: dict[str, str],
        allowed_args: dict[str, list[str]],
        prefix_args: dict[str, list[str]] | None = None,
        mounts: list[FolderMount],
        cwd: str,
        sandbox_root: Path | str = DEFAULT_SANDBOX_ROOT,
        controller: SandboxieController | None = None,
        runner: SandboxRunner | None = None,
    ) -> None:
        if not mounts:
            raise ValueError("At least one FolderMount is required")
        mount_names = [m.name for m in mounts]
        if cwd not in mount_names:
            raise ValueError(
                f"cwd={cwd!r} does not match any mount name: {mount_names}"
            )
        self._preset = preset or BoxConfig()
        self._op_map = op_map
        self._allowed_args = allowed_args
        self._prefix_args = prefix_args or {}
        self._mounts = list(mounts)
        self._cwd = cwd
        self._sandbox_root = Path(sandbox_root)
        self._ctl = controller or SandboxieController()
        self._runner = runner or SandboxRunner()

    def create_workspace(self) -> Workspace:
        """Create a fresh, isolated workspace.

        Directories and Sandboxie file-path restrictions are derived
        from the *mounts* declared at construction time.

        Returns:
            A :class:`Workspace` handle.
        """
        ws_id = uuid.uuid4().hex[:12]
        box = f"agent-{ws_id}"
        root = self._sandbox_root / f"agent-{ws_id}"

        # Create mount directories
        for m in self._mounts:
            (root / m.name).mkdir(parents=True, exist_ok=True)

        # Build BoxConfig from preset + mounts
        read_paths = list(self._preset.read_paths)
        open_paths = list(self._preset.open_paths)
        for m in self._mounts:
            if m.access == "read":
                read_paths.append(str(root / m.name))
            else:
                open_paths.append(str(root / m.name))

        cfg = BoxConfig(
            closed_paths=list(self._preset.closed_paths),
            read_paths=read_paths,
            open_paths=open_paths,
            extra_ini=dict(self._preset.extra_ini),
        )

        self._ctl.ensure_box(box)
        self._ctl.apply_box_config(box, cfg)

        return Workspace(
            id=ws_id,
            root=root,
            box=box,
            _sandbox=self,
            _mounts=self._mounts,
            _cwd=self._cwd,
        )


class Workspace:
    """Active workspace handle with methods for file I/O and execution.

    Created by :meth:`Sandbox.create_workspace`.  Supports the context
    manager protocol — exiting the ``with`` block calls :meth:`destroy`.

    Attributes:
        id: Unique workspace identifier.
        root: Workspace root directory.
        box: Sandboxie box name.
        mounts: Folder mounts declared for this workspace.
    """

    def __init__(
        self,
        *,
        id: str,
        root: Path,
        box: str,
        _sandbox: Sandbox,
        _mounts: list[FolderMount],
        _cwd: str,
    ) -> None:
        self.id = id
        self.root = root
        self.box = box
        self.mounts = list(_mounts)
        self._sandbox = _sandbox
        self._cwd = _cwd
        self._mount_map: dict[str, FolderMount] = {m.name: m for m in _mounts}

    def mount_dir(self, name: str) -> Path:
        """Return the absolute path for the mount named *name*.

        Raises:
            KeyError: If *name* is not a declared mount.
        """
        if name not in self._mount_map:
            raise KeyError(
                f"No mount named {name!r}. " f"Available: {sorted(self._mount_map)}"
            )
        return self.root / name

    @property
    def cwd(self) -> Path:
        """The working directory used by :meth:`run`."""
        return self.root / self._cwd

    # -- context manager -----------------------------------------------------

    def __enter__(self) -> Workspace:
        return self

    def __exit__(self, *exc: object) -> None:
        self.destroy()

    # -- file I/O ------------------------------------------------------------

    def write_file(self, relpath: str, data: bytes) -> None:
        """Write *data* to a file inside a declared mount.

        The target must reside in a mount with ``access="write"``
        **or** ``access="read"`` (host-side writes are allowed to
        read-only mounts so the caller can stage input files before
        sandbox execution).

        Raises:
            PathEscapeError: If *relpath* escapes a mounted directory.
        """
        target = resolve_within(self.root, relpath)
        self._assert_in_any_mount(target, "write")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def read_file(
        self,
        relpath: str,
        max_bytes: int = _DEFAULT_MAX_FILE_BYTES,
    ) -> bytes:
        """Read a file from any declared mount.

        Returns:
            File content (truncated to *max_bytes*).

        Raises:
            PathEscapeError: If *relpath* escapes a mounted directory.
        """
        target = resolve_within(self.root, relpath)
        self._assert_in_any_mount(target, "read")
        raw = target.read_bytes()
        return raw[:max_bytes]

    def list_files(
        self,
        relpath_dir: str,
        *,
        max_entries: int = _DEFAULT_MAX_LIST_ENTRIES,
        glob: str | None = None,
    ) -> list[FileEntry]:
        """List files under a workspace subdirectory.

        Args:
            relpath_dir: Relative directory path (must be inside a mount).
            max_entries: Maximum entries to return.
            glob: Optional glob pattern to filter file names.

        Returns:
            List of :class:`FileEntry` items.

        Raises:
            PathEscapeError: If *relpath_dir* escapes a mounted directory.
        """
        base = resolve_within(self.root, relpath_dir)
        self._assert_in_any_mount(base, "read")
        if not base.is_dir():
            return []

        entries: list[FileEntry] = []
        for item in sorted(base.rglob("*")):
            if glob and not fnmatch.fnmatch(item.name, glob):
                continue
            try:
                rel = str(item.relative_to(self.root.resolve()))
            except ValueError:
                continue
            entries.append(
                FileEntry(
                    relpath=rel,
                    size=item.stat().st_size if item.is_file() else 0,
                    is_dir=item.is_dir(),
                )
            )
            if len(entries) >= max_entries:
                break
        return entries

    # -- execution -----------------------------------------------------------

    def run(
        self,
        op: str,
        args: list[str],
        timeout_sec: int,
        limits: Limits | None = None,
    ) -> RunResult:
        """Run a command inside the sandbox.

        The working directory is the mount specified by *cwd* at
        :class:`Sandbox` construction time.

        Args:
            op: Operation name (must be in the allowlist).
            args: Arguments to pass to the operation.
            timeout_sec: Mandatory timeout in seconds.
            limits: Optional resource limits.

        Returns:
            :class:`RunResult` with exit code, captured output, and
            timeout status.

        Raises:
            CommandNotAllowedError: If *op* or *args* fail validation.
            ReparsePointDetectedError: If reparse points are found.
        """
        sb = self._sandbox
        lim = limits or _DEFAULT_LIMITS
        argv = build_argv(
            op,
            args,
            op_map=sb._op_map,
            allowed_args=sb._allowed_args,
            prefix_args=sb._prefix_args,
        )

        # Pre-flight: scan for reparse points
        assert_no_reparse_points(self.root)

        try:
            result = sb._runner.run(
                self.box,
                argv,
                cwd=str(self.cwd),
                timeout_sec=timeout_sec,
                capture_output=True,
                limits=lim,
            )
        except SandboxTimeoutError:
            return RunResult(returncode=-1, timed_out=True)

        # Post-flight: scan again
        assert_no_reparse_points(self.root)

        stdout = result.stdout
        stderr = result.stderr
        if len(stdout.encode()) > lim.max_stdout_bytes:
            stdout = stdout.encode()[: lim.max_stdout_bytes].decode(errors="replace")
        if len(stderr.encode()) > lim.max_stderr_bytes:
            stderr = stderr.encode()[: lim.max_stderr_bytes].decode(errors="replace")

        return RunResult(
            returncode=result.returncode,
            stdout=stdout,
            stderr=stderr,
        )

    # -- lifecycle -----------------------------------------------------------

    def destroy(self) -> None:
        """Delete the sandbox box and workspace directory tree."""
        try:
            self._sandbox._ctl.delete_box(self.box)
        except Exception:
            pass  # best-effort
        destroy_workspace_dirs(self.root)

    # -- internal helpers ----------------------------------------------------

    def _assert_in_any_mount(
        self,
        target: Path,
        operation: str,
    ) -> None:
        """Ensure *target* is inside a declared mount."""
        resolved = target.resolve()
        for mount in self.mounts:
            mount_resolved = (self.root / mount.name).resolve()
            try:
                resolved.relative_to(mount_resolved)
                return  # inside a mount — OK
            except ValueError:
                continue
        mount_names = [m.name for m in self.mounts]
        raise PathEscapeError(
            f"{operation.title()} target {resolved} is not inside "
            f"any mount ({mount_names})"
        )
