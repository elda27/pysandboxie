"""Tests for pysandboxie.sandbox (Sandbox + Workspace).

Controller and Runner are mocked so Sandboxie is not required.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pysandboxie.exceptions import (
    CommandNotAllowedError,
    PathEscapeError,
    SandboxTimeoutError,
)
from pysandboxie.presets import llm_strict
from pysandboxie.sandbox import Sandbox
from pysandboxie.types import FolderMount, Limits, RunResult

_MOUNTS = [
    FolderMount("input", access="read"),
    FolderMount("work", access="write"),
    FolderMount("output", access="write"),
]


@pytest.fixture
def mock_ctl() -> MagicMock:
    return MagicMock()


@pytest.fixture
def mock_runner() -> MagicMock:
    return MagicMock()


@pytest.fixture
def sandbox(tmp_path: Path, mock_ctl: MagicMock, mock_runner: MagicMock) -> Sandbox:
    return Sandbox(
        preset=llm_strict(),
        op_map={"python": "python.exe", "pytest": "python.exe"},
        allowed_args={
            "python": ["*.py", "-m", "-q", "-v", "--tb=*"],
            "pytest": ["*.py", "-q", "-v", "-x", "--tb=*"],
        },
        prefix_args={"pytest": ["-m", "pytest"]},
        mounts=_MOUNTS,
        cwd="work",
        sandbox_root=tmp_path,
        controller=mock_ctl,
        runner=mock_runner,
    )


class TestSandboxInit:
    def test_no_mounts_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="At least one FolderMount"):
            Sandbox(
                op_map={"python": "python.exe"},
                allowed_args={"python": ["*.py"]},
                mounts=[],
                cwd="work",
                sandbox_root=tmp_path,
            )

    def test_invalid_cwd_raises(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="does not match"):
            Sandbox(
                op_map={"python": "python.exe"},
                allowed_args={"python": ["*.py"]},
                mounts=[FolderMount("work")],
                cwd="missing",
                sandbox_root=tmp_path,
            )


class TestCreateDestroyWorkspace:
    def test_create(self, sandbox: Sandbox, mock_ctl: MagicMock) -> None:
        ws = sandbox.create_workspace()
        assert ws.mount_dir("input").is_dir()
        assert ws.mount_dir("work").is_dir()
        assert ws.mount_dir("output").is_dir()
        mock_ctl.ensure_box.assert_called_once_with(ws.box)
        mock_ctl.apply_box_config.assert_called_once()

    def test_destroy(self, sandbox: Sandbox, mock_ctl: MagicMock) -> None:
        ws = sandbox.create_workspace()
        ws.destroy()
        assert not ws.root.exists()
        mock_ctl.delete_box.assert_called_once_with(ws.box)

    def test_context_manager(self, sandbox: Sandbox, mock_ctl: MagicMock) -> None:
        with sandbox.create_workspace() as ws:
            assert ws.mount_dir("input").is_dir()
        assert not ws.root.exists()
        mock_ctl.delete_box.assert_called_once_with(ws.box)


class TestMountDir:
    def test_known_mount(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        assert ws.mount_dir("input") == ws.root / "input"

    def test_unknown_mount_raises(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        with pytest.raises(KeyError, match="No mount named"):
            ws.mount_dir("nonexistent")


class TestCwd:
    def test_cwd_points_to_mount(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        assert ws.cwd == ws.root / "work"


class TestWriteFile:
    def test_write_input(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        ws.write_file("input/data.json", b'{"key":"val"}')
        assert (ws.mount_dir("input") / "data.json").read_bytes() == b'{"key":"val"}'

    def test_write_work(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        ws.write_file("work/scratch.txt", b"hello")
        assert (ws.mount_dir("work") / "scratch.txt").read_bytes() == b"hello"

    def test_write_outside_mounts_rejected(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        # "other/" is not a declared mount
        (ws.root / "other").mkdir()
        with pytest.raises(PathEscapeError, match="not inside any mount"):
            ws.write_file("other/evil.txt", b"nope")

    def test_traversal_rejected(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        with pytest.raises(PathEscapeError):
            ws.write_file("../escape.txt", b"nope")


class TestReadFile:
    def test_read_output(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        (ws.mount_dir("output") / "result.txt").write_bytes(b"result data")
        data = ws.read_file("output/result.txt")
        assert data == b"result data"

    def test_read_input(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        (ws.mount_dir("input") / "in.txt").write_bytes(b"input data")
        data = ws.read_file("input/in.txt")
        assert data == b"input data"

    def test_max_bytes(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        (ws.mount_dir("output") / "big.bin").write_bytes(b"A" * 1000)
        data = ws.read_file("output/big.bin", max_bytes=10)
        assert len(data) == 10

    def test_traversal_rejected(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        with pytest.raises(PathEscapeError):
            ws.read_file("../secret.txt")


class TestListFiles:
    def test_list_output(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        (ws.mount_dir("output") / "a.txt").write_text("a")
        (ws.mount_dir("output") / "b.txt").write_text("bb")
        entries = ws.list_files("output")
        names = [e.relpath for e in entries]
        assert any("a.txt" in n for n in names)
        assert any("b.txt" in n for n in names)

    def test_glob_filter(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        (ws.mount_dir("output") / "data.json").write_text("{}")
        (ws.mount_dir("output") / "data.txt").write_text("txt")
        entries = ws.list_files("output", glob="*.json")
        assert len(entries) == 1
        assert "data.json" in entries[0].relpath

    def test_max_entries(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        for i in range(10):
            (ws.mount_dir("output") / f"f{i}.txt").write_text(str(i))
        entries = ws.list_files("output", max_entries=3)
        assert len(entries) == 3

    def test_empty_dir(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        entries = ws.list_files("output")
        assert entries == []

    def test_nonexistent_subdir(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        entries = ws.list_files("output/no_such_dir")
        assert entries == []


class TestRun:
    def test_successful_run(self, sandbox: Sandbox, mock_runner: MagicMock) -> None:
        ws = sandbox.create_workspace()
        mock_runner.run.return_value = RunResult(
            returncode=0, stdout="hello\n", stderr=""
        )
        resp = ws.run("python", ["script.py"], timeout_sec=30)
        assert resp.returncode == 0
        assert resp.stdout == "hello\n"
        assert resp.timed_out is False

    def test_cwd_passed_to_runner(
        self, sandbox: Sandbox, mock_runner: MagicMock
    ) -> None:
        ws = sandbox.create_workspace()
        mock_runner.run.return_value = RunResult(returncode=0)
        ws.run("python", ["script.py"], timeout_sec=30)
        _, kwargs = mock_runner.run.call_args
        assert kwargs["cwd"] == str(ws.cwd)

    def test_invalid_op_rejected(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        with pytest.raises(CommandNotAllowedError):
            ws.run("bash", ["-c", "echo hi"], timeout_sec=10)

    def test_invalid_args_rejected(self, sandbox: Sandbox) -> None:
        ws = sandbox.create_workspace()
        with pytest.raises(CommandNotAllowedError):
            ws.run("python", ["-c", "evil"], timeout_sec=10)

    def test_timeout_returns_timed_out(
        self, sandbox: Sandbox, mock_runner: MagicMock
    ) -> None:
        ws = sandbox.create_workspace()
        mock_runner.run.side_effect = SandboxTimeoutError("timed out")
        resp = ws.run("python", ["slow.py"], timeout_sec=1)
        assert resp.timed_out is True
        assert resp.returncode == -1

    def test_output_truncation(self, sandbox: Sandbox, mock_runner: MagicMock) -> None:
        ws = sandbox.create_workspace()
        big_out = "A" * 2_000_000
        mock_runner.run.return_value = RunResult(
            returncode=0, stdout=big_out, stderr=""
        )
        lim = Limits(max_stdout_bytes=100)
        resp = ws.run("python", ["big.py"], timeout_sec=30, limits=lim)
        assert len(resp.stdout.encode()) <= 100


class TestCustomMounts:
    """Verify non-standard mount configurations work correctly."""

    def test_single_mount(self, tmp_path: Path) -> None:
        sb = Sandbox(
            op_map={"python": "python.exe"},
            allowed_args={"python": ["*.py"]},
            mounts=[FolderMount("data", access="write")],
            cwd="data",
            sandbox_root=tmp_path,
            controller=MagicMock(),
            runner=MagicMock(),
        )
        ws = sb.create_workspace()
        ws.write_file("data/file.txt", b"ok")
        assert (ws.mount_dir("data") / "file.txt").read_bytes() == b"ok"

    def test_read_only_mount_is_readable(self, tmp_path: Path) -> None:
        sb = Sandbox(
            op_map={"python": "python.exe"},
            allowed_args={"python": ["*.py"]},
            mounts=[
                FolderMount("src", access="read"),
                FolderMount("out", access="write"),
            ],
            cwd="out",
            sandbox_root=tmp_path,
            controller=MagicMock(),
            runner=MagicMock(),
        )
        ws = sb.create_workspace()
        ws.write_file("src/code.py", b"print(1)")
        data = ws.read_file("src/code.py")
        assert data == b"print(1)"
