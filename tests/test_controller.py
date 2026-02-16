"""Tests for pysandboxie.controller (SandboxieController).

Since Sandboxie is not expected to be present in CI, these tests mock
``run_subprocess`` to verify the correct commands are assembled.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pysandboxie.controller import SandboxieController, _find_executable
from pysandboxie.exceptions import SandboxieNotFoundError
from pysandboxie.policy import BoxConfig
from pysandboxie.types import RunResult


@pytest.fixture
def ctl() -> SandboxieController:
    """Controller with a fake SbieIni.exe path."""
    return SandboxieController(sbie_ini_exe=r"C:\fake\SbieIni.exe")


class TestFindExecutable:
    def test_not_found_raises(self) -> None:
        with patch("pysandboxie.controller.shutil.which", return_value=None):
            with pytest.raises(SandboxieNotFoundError):
                _find_executable("NoSuchTool.exe")

    def test_found_on_path(self) -> None:
        with patch(
            "pysandboxie.controller.shutil.which", return_value=r"C:\bin\Start.exe"
        ):
            assert _find_executable("Start.exe") == Path(r"C:\bin\Start.exe")


class TestEnsureBox:
    @patch("pysandboxie.controller.run_subprocess")
    def test_calls_set_enabled(
        self, mock_run: MagicMock, ctl: SandboxieController
    ) -> None:
        mock_run.return_value = RunResult(returncode=0)
        ctl.ensure_box("MyBox")
        mock_run.assert_called_once_with(
            [r"C:\fake\SbieIni.exe", "set", "MyBox", "Enabled", "y"],
            capture_output=True,
            check=True,
        )


class TestDeleteBox:
    @patch("pysandboxie.controller.run_subprocess")
    def test_calls_delete(self, mock_run: MagicMock, ctl: SandboxieController) -> None:
        mock_run.return_value = RunResult(returncode=0)
        ctl.delete_box("MyBox")
        mock_run.assert_called_once_with(
            [r"C:\fake\SbieIni.exe", "delete", "MyBox"],
            capture_output=True,
            check=True,
        )


class TestApplyBoxConfig:
    @patch("pysandboxie.controller.run_subprocess")
    def test_applies_config(
        self, mock_run: MagicMock, ctl: SandboxieController
    ) -> None:
        mock_run.return_value = RunResult(returncode=0)
        cfg = BoxConfig(
            closed_paths=["C:\\"],
            read_paths=["C:\\input"],
            open_paths=["C:\\work"],
        )
        ctl.apply_box_config("B", cfg)

        # 3 delete calls (clear) + 3 set calls
        assert mock_run.call_count >= 6

    @patch("pysandboxie.controller.run_subprocess")
    def test_clear_ignores_errors(
        self, mock_run: MagicMock, ctl: SandboxieController
    ) -> None:
        """Deleting keys that don't exist should not fail."""
        import subprocess as sp

        def side_effect(argv, **kw):
            if argv[1] == "delete" and len(argv) == 4:
                raise sp.CalledProcessError(1, argv)
            return RunResult(returncode=0)

        mock_run.side_effect = side_effect
        cfg = BoxConfig(open_paths=["C:\\work"])
        # Should not raise even though delete calls fail
        ctl.apply_box_config("B", cfg)
