"""Low-level subprocess wrapper — shell is always disabled, output is capped."""

import subprocess
from pathlib import Path

from pysandboxie.exceptions import SandboxTimeoutError
from pysandboxie.types import RunResult

# Sensible defaults
DEFAULT_MAX_OUTPUT_BYTES = 2_000_000  # 2 MB
DEFAULT_ENCODING = "utf-8"


def run_subprocess(
    argv: list[str],
    *,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout_sec: int | None = None,
    capture_output: bool = True,
    check: bool = False,
    max_stdout_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    max_stderr_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
    stdin_data: str | None = None,
    encoding: str = DEFAULT_ENCODING,
) -> RunResult:
    """Run *argv* as a child process.  ``shell`` is **always** ``False``.

    Args:
        argv: Argument vector (first element is the executable).
        cwd: Working directory.
        env: Environment variable overrides.
        timeout_sec: Kill the process after this many seconds.
        capture_output: Whether to capture stdout/stderr.
        check: If ``True``, raise :class:`subprocess.CalledProcessError` on
            non-zero exit.
        max_stdout_bytes: Truncate stdout to this many bytes.
        max_stderr_bytes: Truncate stderr to this many bytes.
        stdin_data: Optional text to feed to the process's stdin.
        encoding: Character encoding for decoding output.

    Returns:
        A :class:`RunResult` with returncode, stdout, and stderr.

    Raises:
        SandboxTimeoutError: If the process exceeds *timeout_sec*.
        subprocess.CalledProcessError: If *check* is ``True`` and exit code != 0.
    """
    try:
        proc = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            shell=False,
            capture_output=capture_output,
            timeout=timeout_sec,
            input=stdin_data.encode(encoding) if stdin_data else None,
        )
    except subprocess.TimeoutExpired as exc:
        raise SandboxTimeoutError(
            f"Process timed out after {timeout_sec}s: {argv}"
        ) from exc

    stdout = ""
    stderr = ""
    if capture_output:
        raw_out = proc.stdout or b""
        raw_err = proc.stderr or b""
        if len(raw_out) > max_stdout_bytes:
            raw_out = raw_out[:max_stdout_bytes]
        if len(raw_err) > max_stderr_bytes:
            raw_err = raw_err[:max_stderr_bytes]
        stdout = raw_out.decode(encoding, errors="replace")
        stderr = raw_err.decode(encoding, errors="replace")

    if check and proc.returncode != 0:
        raise subprocess.CalledProcessError(
            proc.returncode, argv, output=stdout, stderr=stderr
        )

    return RunResult(
        returncode=proc.returncode,
        stdout=stdout,
        stderr=stderr,
    )
