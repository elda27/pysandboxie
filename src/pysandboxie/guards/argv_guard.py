"""ArgvGuard — validate op and arguments for LLM-level execution.

All configuration (allowed ops, allowed arg patterns, prefix args) must be
provided explicitly by the caller.  No implicit defaults are embedded here
because what constitutes a safe default is context-dependent.

Argument validation uses an **allow-list** approach: only arguments that
match at least one allowed pattern are accepted.
"""

import fnmatch

from pysandboxie.exceptions import CommandNotAllowedError


def validate_op(op: str, *, op_map: dict[str, str]) -> str:
    """Return the executable path for *op*, or raise if unknown.

    Args:
        op: Operation name (e.g. ``"python"``).
        op_map: Mapping from allowed operation names to executable paths.

    Returns:
        Executable file name.

    Raises:
        CommandNotAllowedError: If *op* is not in the allow-list.
    """
    if op not in op_map:
        raise CommandNotAllowedError(
            f"Operation '{op}' is not allowed. Allowed: {sorted(op_map)}"
        )
    return op_map[op]


def validate_args(
    op: str,
    args: list[str],
    *,
    allowed_args: dict[str, list[str]],
) -> None:
    """Validate that every element in *args* matches an allowed pattern.

    Uses an **allow-list**: each argument must match at least one glob
    pattern in ``allowed_args[op]``.  If *op* has no entry the argument
    list must be empty.

    Args:
        op: Operation name.
        args: User-supplied argument list.
        allowed_args: Mapping from op name to a list of
            :func:`fnmatch.fnmatch` patterns that arguments are checked
            against (e.g. ``["*.py", "-q", "-v", "--tb=*"]``).

    Raises:
        CommandNotAllowedError: If any argument does not match an allowed
            pattern.
    """
    patterns = allowed_args.get(op, [])

    for arg in args:
        if not any(fnmatch.fnmatch(arg, pat) for pat in patterns):
            raise CommandNotAllowedError(
                f"Argument '{arg}' is not allowed for op '{op}'"
            )


def build_argv(
    op: str,
    args: list[str],
    *,
    op_map: dict[str, str],
    allowed_args: dict[str, list[str]],
    prefix_args: dict[str, list[str]] | None = None,
) -> list[str]:
    """Build a full argv list from *op* and *args*, after validation.

    Args:
        op: Operation name.
        args: User-supplied argument list.
        op_map: Mapping from allowed operation names to executable paths.
        allowed_args: Per-op argument allow-list (see :func:`validate_args`).
        prefix_args: Optional per-op arguments to inject between the
            executable and user args (e.g. ``{"pytest": ["-m", "pytest"]}``).

    Returns:
        Full ``argv`` list (executable + prefix args + user args).

    Raises:
        CommandNotAllowedError: If validation fails.
    """
    exe = validate_op(op, op_map=op_map)
    validate_args(op, args, allowed_args=allowed_args)
    prefix = (prefix_args or {}).get(op, [])
    return [exe, *prefix, *args]
