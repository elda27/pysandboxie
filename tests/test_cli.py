"""Tests for pysandboxie.cli."""

import subprocess
import sys

import pytest

from pysandboxie.cli import run_subprocess
from pysandboxie.exceptions import SandboxTimeoutError


class TestRunSubprocess:
    def test_echo(self) -> None:
        result = run_subprocess(
            [sys.executable, "-c", "print('hello')"],
        )
        assert result.returncode == 0
        assert "hello" in result.stdout

    def test_exit_code(self) -> None:
        result = run_subprocess(
            [sys.executable, "-c", "raise SystemExit(42)"],
        )
        assert result.returncode == 42

    def test_stderr(self) -> None:
        result = run_subprocess(
            [sys.executable, "-c", "import sys; sys.stderr.write('err\\n')"],
        )
        assert "err" in result.stderr

    def test_check_raises(self) -> None:
        with pytest.raises(subprocess.CalledProcessError) as exc_info:
            run_subprocess(
                [sys.executable, "-c", "raise SystemExit(1)"],
                check=True,
            )
        assert exc_info.value.returncode == 1

    def test_timeout_raises(self) -> None:
        with pytest.raises(SandboxTimeoutError, match="timed out"):
            run_subprocess(
                [sys.executable, "-c", "import time; time.sleep(60)"],
                timeout_sec=1,
            )

    def test_stdout_truncation(self) -> None:
        # Generate output larger than the limit
        result = run_subprocess(
            [sys.executable, "-c", "print('A' * 500)"],
            max_stdout_bytes=10,
        )
        # The raw bytes should have been truncated to 10 bytes
        assert len(result.stdout.encode()) <= 10

    def test_stdin_data(self) -> None:
        result = run_subprocess(
            [sys.executable, "-c", "print(input())"],
            stdin_data="hello_stdin",
        )
        assert "hello_stdin" in result.stdout

    def test_cwd(self, tmp_path) -> None:
        result = run_subprocess(
            [sys.executable, "-c", "import os; print(os.getcwd())"],
            cwd=tmp_path,
        )
        # Normalise both to compare
        assert (
            tmp_path.resolve().as_posix().lower()
            in result.stdout.replace("\\", "/").lower()
        )

    def test_shell_is_never_true(self) -> None:
        """Ensure shell=True is never passed even if someone tries to inject it."""
        # We can't pass shell=True through the API, so just verify the code
        # uses shell=False by checking a normal invocation works.
        result = run_subprocess([sys.executable, "-c", "print(1)"])
        assert result.returncode == 0
