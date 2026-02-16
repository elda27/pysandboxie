"""Tests for pysandboxie.policy."""

from pysandboxie.policy import BoxConfig


class TestBoxConfig:
    def test_empty(self) -> None:
        cfg = BoxConfig()
        assert cfg.to_ini_lines() == []

    def test_closed_paths(self) -> None:
        cfg = BoxConfig(closed_paths=["C:\\"])
        lines = cfg.to_ini_lines()
        assert lines == ["ClosedFilePath=C:\\"]

    def test_read_paths(self) -> None:
        cfg = BoxConfig(read_paths=["C:\\data"])
        lines = cfg.to_ini_lines()
        assert lines == ["ReadFilePath=C:\\data"]

    def test_open_paths(self) -> None:
        cfg = BoxConfig(open_paths=["C:\\work"])
        lines = cfg.to_ini_lines()
        assert lines == ["OpenFilePath=C:\\work"]

    def test_combined(self) -> None:
        cfg = BoxConfig(
            closed_paths=["C:\\"],
            read_paths=["C:\\input"],
            open_paths=["C:\\work", "C:\\output"],
        )
        lines = cfg.to_ini_lines()
        assert len(lines) == 4
        assert lines[0] == "ClosedFilePath=C:\\"
        assert lines[1] == "ReadFilePath=C:\\input"
        assert lines[2] == "OpenFilePath=C:\\work"
        assert lines[3] == "OpenFilePath=C:\\output"

    def test_extra_ini_string(self) -> None:
        cfg = BoxConfig(extra_ini={"NetworkAccess": "Block"})
        lines = cfg.to_ini_lines()
        assert lines == ["NetworkAccess=Block"]

    def test_extra_ini_list(self) -> None:
        cfg = BoxConfig(extra_ini={"ProcessGroup": ["A", "B"]})
        lines = cfg.to_ini_lines()
        assert lines == ["ProcessGroup=A", "ProcessGroup=B"]
