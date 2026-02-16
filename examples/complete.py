"""Complete example — workspace lifecycle, file I/O, error handling."""

from pysandboxie import FolderMount, Sandbox, presets
from pysandboxie.exceptions import CommandNotAllowedError, PathEscapeError

sb = Sandbox(
    preset=presets.llm_strict(),
    op_map={
        "python": "python.exe",
        "pytest": "python.exe",
    },
    allowed_args={
        "python": ["*.py", "-u", "-B"],
        "pytest": ["-m", "pytest", "-q", "-v", "--tb=*"],
    },
    prefix_args={
        "pytest": ["-m", "pytest"],
    },
    mounts=[
        FolderMount("input", access="read"),
        FolderMount("work", access="write"),
        FolderMount("output", access="write"),
    ],
    cwd="work",
)

# ── Workspace lifecycle (auto-destroy via context manager) ───────

with sb.create_workspace() as ws:
    # Place input file
    ws.write_file("input/task.json", b'{"task": "hello world"}')

    # Place script
    ws.write_file(
        "work/run.py",
        b"""\
import json, pathlib
task = json.loads(pathlib.Path("../input/task.json").read_text())
result = {"status": "ok", "echo": task["task"]}
pathlib.Path("../output/result.json").write_text(json.dumps(result))
print("Done!")
""",
    )

    # Execute
    result = ws.run(op="python", args=["run.py"], timeout_sec=30)
    print(f"rc={result.returncode}  stdout={result.stdout.strip()!r}")

    # Read output artifact
    data = ws.read_file("output/result.json")
    print(f"result: {data.decode()}")

    # List files
    for f in ws.list_files("output"):
        print(f"  {f.relpath} ({f.size} bytes)")

# ── Error handling ───────────────────────────────────────────────

with sb.create_workspace() as ws:
    # Unregistered op
    try:
        ws.run(op="bash", args=["-c", "echo hi"], timeout_sec=10)
    except CommandNotAllowedError as e:
        print(f"Blocked: {e}")

    # Directory traversal
    try:
        ws.write_file("../../etc/passwd", b"hacked")
    except PathEscapeError as e:
        print(f"Blocked: {e}")

    # Timeout
    ws.write_file("work/slow.py", b"import time; time.sleep(9999)")
    result = ws.run(op="python", args=["slow.py"], timeout_sec=2)
    print(f"timed_out={result.timed_out}")
