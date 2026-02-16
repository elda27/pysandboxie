"""Tests for pysandboxie.types."""

from pysandboxie.types import (
    FileEntry,
    FolderMount,
    Limits,
    RunResult,
)


class TestFolderMount:
    def test_defaults(self) -> None:
        m = FolderMount("work")
        assert m.name == "work"
        assert m.access == "write"

    def test_read_only(self) -> None:
        m = FolderMount("input", access="read")
        assert m.access == "read"

    def test_frozen(self) -> None:
        m = FolderMount("work")
        try:
            m.name = "other"  # type: ignore[misc]
            raise AssertionError("Should not allow mutation")
        except AttributeError:
            pass


class TestLimits:
    def test_defaults(self) -> None:
        lim = Limits()
        assert lim.max_stdout_bytes == 1_000_000
        assert lim.max_stderr_bytes == 1_000_000
        assert lim.max_memory_bytes is None
        assert lim.max_processes is None

    def test_custom(self) -> None:
        lim = Limits(max_stdout_bytes=100, max_processes=5)
        assert lim.max_stdout_bytes == 100
        assert lim.max_processes == 5


class TestRunResult:
    def test_defaults(self) -> None:
        r = RunResult(returncode=0)
        assert r.stdout == ""
        assert r.stderr == ""
        assert r.timed_out is False

    def test_with_output(self) -> None:
        r = RunResult(returncode=1, stdout="out", stderr="err")
        assert r.returncode == 1
        assert r.stdout == "out"
        assert r.stderr == "err"

    def test_timed_out(self) -> None:
        r = RunResult(returncode=-1, timed_out=True)
        assert r.timed_out is True


class TestFileEntry:
    def test_fields(self) -> None:
        e = FileEntry(relpath="output/result.json", size=42, is_dir=False)
        assert e.relpath == "output/result.json"
        assert e.size == 42
        assert e.is_dir is False
