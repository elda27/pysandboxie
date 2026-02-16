"""Tests for pysandboxie.presets."""

from pysandboxie.presets import dev_relaxed, llm_strict


class TestLlmStrict:
    def test_closes_c_drive(self) -> None:
        cfg = llm_strict()
        assert "C:\\" in cfg.closed_paths

    def test_no_read_or_open(self) -> None:
        cfg = llm_strict()
        assert cfg.read_paths == []
        assert cfg.open_paths == []


class TestDevRelaxed:
    def test_empty(self) -> None:
        cfg = dev_relaxed()
        assert cfg.closed_paths == []
        assert cfg.read_paths == []
        assert cfg.open_paths == []
        assert cfg.to_ini_lines() == []
