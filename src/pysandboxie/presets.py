"""Preset configurations for common use-cases."""

from pysandboxie.policy import BoxConfig


def llm_strict() -> BoxConfig:
    r"""Return a strict preset suitable for LLM / agent workloads.

    * ``ClosedFilePath=C:\`` — deny everything by default.
    * Per-mount ``ReadFilePath`` / ``OpenFilePath`` are applied
      automatically by :class:`~pysandboxie.sandbox.Sandbox` based on
      the declared :class:`~pysandboxie.types.FolderMount` list.

    Returns:
        A :class:`BoxConfig` with ``C:\`` closed.
    """
    return BoxConfig(
        closed_paths=["C:\\"],
    )


def dev_relaxed() -> BoxConfig:
    """Return a relaxed preset for human developers.

    Applies no file-path restrictions — suitable for experimentation
    where the developer is in control.

    Returns:
        An empty :class:`BoxConfig`.
    """
    return BoxConfig()
