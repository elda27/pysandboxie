"""Tests for pysandboxie.guards (path_guard, link_guard, argv_guard)."""

from pathlib import Path

import pytest

from pysandboxie.exceptions import (
    CommandNotAllowedError,
    PathEscapeError,
    ReparsePointDetectedError,
)
from pysandboxie.guards.argv_guard import (
    build_argv,
    validate_args,
    validate_op,
)
from pysandboxie.guards.link_guard import (
    assert_no_reparse_points,
    scan_reparse_points,
)
from pysandboxie.guards.path_guard import resolve_within, validate_relpath

# ── PathGuard ────────────────────────────────────────────────────────────────


class TestValidateRelpath:
    def test_simple(self) -> None:
        assert (
            validate_relpath("input/task.json") == r"input\task.json"
            or validate_relpath("input/task.json") == "input/task.json"
        )

    def test_rejects_absolute_windows(self) -> None:
        with pytest.raises(PathEscapeError, match="Absolute path"):
            validate_relpath(r"C:\secret")

    def test_rejects_absolute_posix(self) -> None:
        with pytest.raises(PathEscapeError, match="Absolute path"):
            validate_relpath("/etc/passwd")

    def test_rejects_dotdot(self) -> None:
        with pytest.raises(PathEscapeError, match="Path traversal"):
            validate_relpath("../escape")

    def test_rejects_embedded_dotdot(self) -> None:
        with pytest.raises(PathEscapeError, match="Path traversal"):
            validate_relpath("input/../../escape")

    def test_dot_is_ok(self) -> None:
        result = validate_relpath(".")
        assert result == "."


class TestResolveWithin:
    def test_normal(self, tmp_path: Path) -> None:
        (tmp_path / "sub").mkdir()
        resolved = resolve_within(tmp_path, "sub")
        assert resolved == (tmp_path / "sub").resolve()

    def test_rejects_escape(self, tmp_path: Path) -> None:
        with pytest.raises(PathEscapeError):
            resolve_within(tmp_path, "../escape")

    def test_rejects_absolute(self, tmp_path: Path) -> None:
        with pytest.raises(PathEscapeError):
            resolve_within(tmp_path, r"C:\Windows")


# ── LinkGuard ────────────────────────────────────────────────────────────────


class TestScanReparsePoints:
    def test_clean_directory(self, tmp_path: Path) -> None:
        (tmp_path / "a.txt").write_text("hello")
        (tmp_path / "sub").mkdir()
        (tmp_path / "sub" / "b.txt").write_text("world")
        assert scan_reparse_points(tmp_path) == []

    def test_detects_symlink(self, tmp_path: Path) -> None:
        target = tmp_path / "real.txt"
        target.write_text("data")
        link = tmp_path / "link.txt"
        try:
            link.symlink_to(target)
        except OSError:
            pytest.skip(
                "Cannot create symlinks (needs elevated privileges or dev mode)"
            )
        found = scan_reparse_points(tmp_path)
        assert len(found) >= 1
        assert link in found


class TestAssertNoReparsePoints:
    def test_clean(self, tmp_path: Path) -> None:
        (tmp_path / "ok.txt").write_text("fine")
        assert_no_reparse_points(tmp_path)  # should not raise

    def test_raises_on_symlink(self, tmp_path: Path) -> None:
        target = tmp_path / "real.txt"
        target.write_text("data")
        link = tmp_path / "link.txt"
        try:
            link.symlink_to(target)
        except OSError:
            pytest.skip("Cannot create symlinks")
        with pytest.raises(ReparsePointDetectedError, match="Reparse point"):
            assert_no_reparse_points(tmp_path)


# ── ArgvGuard ────────────────────────────────────────────────────────────────

# Explicit policies used throughout argv guard tests.
_OP_MAP: dict[str, str] = {
    "python": "python.exe",
    "pytest": "python.exe",
}

_ALLOWED_ARGS: dict[str, list[str]] = {
    "python": ["*.py", "-m", "-q", "-v", "--tb=*"],
    "pytest": ["*.py", "-q", "-v", "-x", "--tb=*"],
}

_PREFIX_ARGS: dict[str, list[str]] = {
    "pytest": ["-m", "pytest"],
}


class TestValidateOp:
    def test_python(self) -> None:
        assert validate_op("python", op_map=_OP_MAP) == "python.exe"

    def test_pytest(self) -> None:
        assert validate_op("pytest", op_map=_OP_MAP) == "python.exe"

    def test_unknown_raises(self) -> None:
        with pytest.raises(CommandNotAllowedError, match="not allowed"):
            validate_op("bash", op_map=_OP_MAP)

    def test_custom_map(self) -> None:
        assert validate_op("node", op_map={"node": "node.exe"}) == "node.exe"


class TestValidateArgs:
    def test_safe_args(self) -> None:
        # -m and -q are explicitly allowed
        validate_args("python", ["-m", "-q"], allowed_args=_ALLOWED_ARGS)

    def test_rejects_dash_c(self) -> None:
        with pytest.raises(CommandNotAllowedError, match="-c"):
            validate_args(
                "python",
                ["-c", "import os; os.system('rm -rf /')"],
                allowed_args=_ALLOWED_ARGS,
            )

    def test_rejects_pip(self) -> None:
        with pytest.raises(CommandNotAllowedError, match="not allowed"):
            validate_args("python", ["pip"], allowed_args=_ALLOWED_ARGS)

    def test_rejects_unlisted_arg(self) -> None:
        with pytest.raises(CommandNotAllowedError):
            validate_args("python", ["--evil"], allowed_args=_ALLOWED_ARGS)

    def test_allows_py_file(self) -> None:
        validate_args("python", ["script.py"], allowed_args=_ALLOWED_ARGS)

    def test_empty_allowlist_rejects_everything(self) -> None:
        with pytest.raises(CommandNotAllowedError):
            validate_args("python", ["anything"], allowed_args={})


class TestBuildArgv:
    def test_python_simple(self) -> None:
        argv = build_argv(
            "python",
            ["script.py"],
            op_map=_OP_MAP,
            allowed_args=_ALLOWED_ARGS,
        )
        assert argv == ["python.exe", "script.py"]

    def test_pytest_adds_prefix(self) -> None:
        argv = build_argv(
            "pytest",
            ["-q"],
            op_map=_OP_MAP,
            allowed_args=_ALLOWED_ARGS,
            prefix_args=_PREFIX_ARGS,
        )
        assert argv == ["python.exe", "-m", "pytest", "-q"]

    def test_rejects_invalid_op(self) -> None:
        with pytest.raises(CommandNotAllowedError):
            build_argv(
                "bash",
                ["-c", "echo hi"],
                op_map=_OP_MAP,
                allowed_args=_ALLOWED_ARGS,
            )

    def test_rejects_invalid_args(self) -> None:
        with pytest.raises(CommandNotAllowedError):
            build_argv(
                "python",
                ["-c", "evil"],
                op_map=_OP_MAP,
                allowed_args=_ALLOWED_ARGS,
            )
