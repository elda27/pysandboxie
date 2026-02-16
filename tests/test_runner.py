"""Tests for pysandboxie.runner (SandboxRunner).

All tests mock ``run_subprocess`` to avoid requiring Sandboxie.
"""

from unittest.mock import MagicMock, patch

import pytest

from pysandboxie.runner import SandboxRunner
from pysandboxie.types import Limits, RunResult


@pytest.fixture
def runner() -> SandboxRunner:
    return SandboxRunner(start_exe=r"C:\fake\Start.exe")


class TestRun:
    @patch("pysandboxie.cli.run_subprocess")
    def test_builds_correct_argv(
        self, mock_run: MagicMock, runner: SandboxRunner
    ) -> None:
        mock_run.return_value = RunResult(returncode=0, stdout="ok")
        result = runner.run("TestBox", ["python", "script.py"], timeout_sec=30)

        mock_run.assert_called_once_with(
            [r"C:\fake\Start.exe", "/box:TestBox", "/wait", "python", "script.py"],
            cwd=None,
            env=None,
            timeout_sec=30,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0
        assert result.stdout == "ok"

    @patch("pysandboxie.cli.run_subprocess")
    def test_passes_cwd(self, mock_run: MagicMock, runner: SandboxRunner) -> None:
        mock_run.return_value = RunResult(returncode=0)
        runner.run("B", ["cmd"], cwd=r"C:\work")
        _, kwargs = mock_run.call_args
        assert kwargs["cwd"] == r"C:\work"

    @patch("pysandboxie.cli.run_subprocess")
    def test_no_job_object_without_limits(
        self, mock_run: MagicMock, runner: SandboxRunner
    ) -> None:
        """When limits have no memory/process caps, fast path (run_subprocess) is used."""
        mock_run.return_value = RunResult(returncode=0)
        runner.run("B", ["cmd"], limits=Limits())
        mock_run.assert_called_once()

    @patch("pysandboxie.runner.SandboxRunner._run_with_job_object")
    def test_uses_job_object_with_memory_limit(
        self, mock_job: MagicMock, runner: SandboxRunner
    ) -> None:
        mock_job.return_value = RunResult(returncode=0)
        lim = Limits(max_memory_bytes=100_000_000)
        runner.run("B", ["cmd"], limits=lim)
        mock_job.assert_called_once()

    @patch("pysandboxie.runner.SandboxRunner._run_with_job_object")
    def test_uses_job_object_with_process_limit(
        self, mock_job: MagicMock, runner: SandboxRunner
    ) -> None:
        mock_job.return_value = RunResult(returncode=0)
        lim = Limits(max_processes=5)
        runner.run("B", ["cmd"], limits=lim)
        mock_job.assert_called_once()


class TestCheckOutput:
    @patch("pysandboxie.cli.run_subprocess")
    def test_returns_stdout(self, mock_run: MagicMock, runner: SandboxRunner) -> None:
        mock_run.return_value = RunResult(returncode=0, stdout="result\n")
        out = runner.check_output("B", ["echo", "hi"])
        assert out == "result\n"

    @patch("pysandboxie.cli.run_subprocess")
    def test_raises_on_failure(
        self, mock_run: MagicMock, runner: SandboxRunner
    ) -> None:
        import subprocess as sp

        mock_run.side_effect = sp.CalledProcessError(1, ["cmd"])
        with pytest.raises(sp.CalledProcessError):
            runner.check_output("B", ["fail"])
