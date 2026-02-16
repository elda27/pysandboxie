"""SandboxRunner — execute commands inside a Sandboxie box via Start.exe."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from pysandboxie.cli import DEFAULT_ENCODING, DEFAULT_MAX_OUTPUT_BYTES
from pysandboxie.controller import _find_executable
from pysandboxie.exceptions import SandboxTimeoutError
from pysandboxie.types import Limits, RunResult

logger = logging.getLogger(__name__)


def _needs_job_object(limits: Limits | None) -> bool:
    """Return ``True`` if *limits* request memory or process restrictions."""
    if limits is None:
        return False
    return limits.max_memory_bytes is not None or limits.max_processes is not None


class SandboxRunner:
    """Run programs inside a Sandboxie box.

    Uses ``Start.exe /box:<name> /wait ...`` to launch the target process
    inside the specified sandbox.

    When :class:`~pysandboxie.types.Limits` includes ``max_memory_bytes`` or
    ``max_processes``, the child process is assigned to a Win32 Job Object
    so the OS kernel enforces those constraints.

    Args:
        start_exe: Explicit path to Sandboxie's ``Start.exe``.
            If ``None``, the executable is auto-detected.
    """

    def __init__(self, start_exe: str | Path | None = None) -> None:
        if start_exe is not None:
            self._start = Path(start_exe)
        else:
            self._start = _find_executable("Start.exe")

    # -- public API ----------------------------------------------------------

    def run(
        self,
        box: str,
        argv: list[str],
        *,
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        timeout_sec: int | None = None,
        capture_output: bool = True,
        check: bool = False,
        limits: Limits | None = None,
    ) -> RunResult:
        """Execute *argv* inside Sandboxie box *box*.

        ``shell`` is **always** ``False``.

        Args:
            box: Sandboxie box name.
            argv: Argument vector for the child process.
            cwd: Working directory for the child.
            env: Environment variable overrides.
            timeout_sec: Kill after this many seconds.
            capture_output: Capture stdout/stderr.
            check: Raise on non-zero exit.
            limits: Optional resource limits.  When ``max_memory_bytes`` or
                ``max_processes`` is set, a Win32 Job Object is applied.

        Returns:
            :class:`RunResult` containing exit code & captured output.
        """
        full_argv = [
            str(self._start),
            f"/box:{box}",
            "/wait",
            *argv,
        ]

        if _needs_job_object(limits):
            return self._run_with_job_object(
                full_argv,
                limits=limits,  # type: ignore[arg-type]
                cwd=cwd,
                env=env,
                timeout_sec=timeout_sec,
                capture_output=capture_output,
                check=check,
            )

        # Fast path — no Job Object needed, use simple subprocess.run
        from pysandboxie.cli import run_subprocess

        return run_subprocess(
            full_argv,
            cwd=cwd,
            env=env,
            timeout_sec=timeout_sec,
            capture_output=capture_output,
            check=check,
        )

    # -- private helpers -----------------------------------------------------

    @staticmethod
    def _run_with_job_object(
        argv: list[str],
        *,
        limits: Limits,
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        timeout_sec: int | None = None,
        capture_output: bool = True,
        check: bool = False,
    ) -> RunResult:
        """Spawn the process via ``Popen`` and assign it to a Job Object."""
        from pysandboxie.limits.job_object import (
            assign_process_to_job,
            job_object,
        )

        stdout_pipe = subprocess.PIPE if capture_output else None
        stderr_pipe = subprocess.PIPE if capture_output else None

        with job_object(limits) as job_handle:
            proc = subprocess.Popen(
                argv,
                cwd=cwd,
                env=env,
                shell=False,
                stdout=stdout_pipe,
                stderr=stderr_pipe,
            )

            # Assign immediately — the process is suspended-enough on
            # Windows for Start.exe to still be setting up the sandbox.
            try:
                assign_process_to_job(job_handle, int(proc._handle))  # noqa: SLF001
            except OSError:
                logger.warning(
                    "Failed to assign PID %d to Job Object; "
                    "resource limits will NOT be enforced",
                    proc.pid,
                )

            try:
                raw_out, raw_err = proc.communicate(timeout=timeout_sec)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise SandboxTimeoutError(
                    f"Process timed out after {timeout_sec}s: {argv}"
                )

        stdout = ""
        stderr = ""
        if capture_output:
            raw_out = raw_out or b""
            raw_err = raw_err or b""
            if len(raw_out) > DEFAULT_MAX_OUTPUT_BYTES:
                raw_out = raw_out[:DEFAULT_MAX_OUTPUT_BYTES]
            if len(raw_err) > DEFAULT_MAX_OUTPUT_BYTES:
                raw_err = raw_err[:DEFAULT_MAX_OUTPUT_BYTES]
            stdout = raw_out.decode(DEFAULT_ENCODING, errors="replace")
            stderr = raw_err.decode(DEFAULT_ENCODING, errors="replace")

        if check and proc.returncode != 0:
            raise subprocess.CalledProcessError(
                proc.returncode, argv, output=stdout, stderr=stderr
            )

        return RunResult(
            returncode=proc.returncode,
            stdout=stdout,
            stderr=stderr,
        )

    def check_output(
        self,
        box: str,
        argv: list[str],
        *,
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        timeout_sec: int | None = None,
        limits: Limits | None = None,
    ) -> str:
        """Run *argv* in *box* and return stdout.  Raises on non-zero exit.

        Args:
            box: Sandboxie box name.
            argv: Argument vector.
            cwd: Working directory.
            env: Environment variable overrides.
            timeout_sec: Kill after this many seconds.
            limits: Optional resource limits.

        Returns:
            Decoded stdout string.
        """
        result = self.run(
            box,
            argv,
            cwd=cwd,
            env=env,
            timeout_sec=timeout_sec,
            capture_output=True,
            check=True,
            limits=limits,
        )
        return result.stdout
