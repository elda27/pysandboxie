"""Rejection demo — every call here is expected to FAIL.

Only 'python' is registered in op_map, so
dir (read), copy nul (write), cmd, powershell, etc. are all blocked.
"""

from pysandboxie import FolderMount, Sandbox, presets
from pysandboxie.exceptions import CommandNotAllowedError, PathEscapeError

sb = Sandbox(
    preset=presets.llm_strict(),
    op_map={"python": "python.exe"},
    allowed_args={"python": ["*.py", "-c"]},
    mounts=[FolderMount("work", access="write")],
    cwd="work",
)

with sb.create_workspace() as ws:
    # ── Unregistered commands ──────────────────────────────────
    #  dir        → list files (read)
    #  copy nul   → create empty file (write)
    #  cmd        → launch shell
    #  powershell → launch shell

    for op in ("dir", "copy", "cmd", "powershell"):
        try:
            ws.run(op=op, args=[], timeout_sec=5)
        except CommandNotAllowedError:
            print(f"[BLOCKED] {op}")

    # ── Allowed vs forbidden execution ────────────────────────
    ws.run(op="python", args=["-c", "print('hi')"], timeout_sec=5)
    ws.run(op="python", args=["-c", "import os; print(os.listdir('.'))"], timeout_sec=5)

    # ── Directory traversal ───────────────────────────────────

    try:
        ws.read_file("../../Windows/System32/config/SAM")
    except PathEscapeError:
        print("[BLOCKED] read ../../")

    try:
        ws.write_file("../../evil.txt", b"hacked")
    except PathEscapeError:
        print("[BLOCKED] write ../../")

    # ── Timeout ──────────────────────────────────────────────

    ws.write_file("work/hang.py", b"import time; time.sleep(9999)")
    result = ws.run(op="python", args=["hang.py"], timeout_sec=2)
    print(f"[TIMEOUT] timed_out={result.timed_out}")
