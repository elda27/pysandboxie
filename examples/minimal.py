"""Minimal example — pysandboxie."""

from pysandboxie import FolderMount, Sandbox, presets

sb = Sandbox(
    preset=presets.llm_strict(),
    op_map={"python": "python.exe"},
    allowed_args={"python": ["*.py"]},
    mounts=[
        FolderMount("input", access="read"),  # ReadFilePath
        FolderMount("work", access="write"),  # OpenFilePath
        FolderMount("output", access="write"),  # OpenFilePath
    ],
    cwd="work",
)

with sb.create_workspace() as ws:
    ws.write_file("work/hello.py", b"print('Hello from sandbox!')")
    result = ws.run(op="python", args=["hello.py"], timeout_sec=30)
    print(result.stdout)
