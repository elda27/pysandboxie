"""Tests for pysandboxie.workspace."""

from pathlib import Path

from pysandboxie.workspace import destroy_workspace_dirs


class TestDestroyWorkspaceDirs:
    def test_removes_tree(self, tmp_path: Path) -> None:
        root = tmp_path / "ws"
        (root / "work").mkdir(parents=True)
        (root / "work" / "file.txt").write_text("data")
        assert root.exists()
        destroy_workspace_dirs(root)
        assert not root.exists()

    def test_noop_if_missing(self, tmp_path: Path) -> None:
        root = tmp_path / "nonexistent"
        destroy_workspace_dirs(root)  # should not raise
