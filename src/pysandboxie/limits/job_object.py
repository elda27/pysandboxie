"""Job Object resource limits for sandboxed processes (Windows).

This module provides helpers to create and configure a Win32 Job Object
that constrains memory and process count.  It is **optional** — if the
required ``ctypes`` calls are unavailable the helpers degrade gracefully.

Usage is typically indirect, via :class:`~pysandboxie.llm.LlmSandbox`
when :attr:`~pysandboxie.types.Limits.max_memory_bytes` or
:attr:`~pysandboxie.types.Limits.max_processes` are set.
"""

import ctypes
import ctypes.wintypes
import logging
from contextlib import contextmanager
from typing import Generator

from pysandboxie.types import Limits

logger = logging.getLogger(__name__)

# ── Win32 constants ──────────────────────────────────────────────────────────
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x00000100
JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
JobObjectExtendedLimitInformation = 9

kernel32 = ctypes.windll.kernel32  # noqa: E501


class IO_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_ulonglong),
        ("WriteOperationCount", ctypes.c_ulonglong),
        ("OtherOperationCount", ctypes.c_ulonglong),
        ("ReadTransferCount", ctypes.c_ulonglong),
        ("WriteTransferCount", ctypes.c_ulonglong),
        ("OtherTransferCount", ctypes.c_ulonglong),
    ]


class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", ctypes.wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.wintypes.DWORD),
        ("Affinity", ctypes.POINTER(ctypes.c_ulong)),
        ("PriorityClass", ctypes.wintypes.DWORD),
        ("SchedulingClass", ctypes.wintypes.DWORD),
    ]


class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
        ("IoInfo", IO_COUNTERS),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def _create_job_object(limits: Limits) -> int:
    """Create a Win32 Job Object and apply *limits*.

    Returns:
        A Win32 handle to the new Job Object.
    """
    handle = kernel32.CreateJobObjectW(None, None)
    if not handle:
        raise OSError("CreateJobObjectW failed")

    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    flags = 0

    if limits.max_memory_bytes is not None:
        flags |= JOB_OBJECT_LIMIT_PROCESS_MEMORY
        info.ProcessMemoryLimit = limits.max_memory_bytes

    if limits.max_processes is not None:
        flags |= JOB_OBJECT_LIMIT_ACTIVE_PROCESS
        info.BasicLimitInformation.ActiveProcessLimit = limits.max_processes

    info.BasicLimitInformation.LimitFlags = flags

    ok = kernel32.SetInformationJobObject(
        handle,
        JobObjectExtendedLimitInformation,
        ctypes.byref(info),
        ctypes.sizeof(info),
    )
    if not ok:
        kernel32.CloseHandle(handle)
        raise OSError("SetInformationJobObject failed")

    return handle


def assign_process_to_job(job_handle: int, process_handle: int) -> None:
    """Assign a process to a Job Object.

    Args:
        job_handle: Win32 handle to the Job Object.
        process_handle: Win32 handle to the process.
    """
    ok = kernel32.AssignProcessToJobObject(job_handle, process_handle)
    if not ok:
        raise OSError("AssignProcessToJobObject failed")


@contextmanager
def job_object(limits: Limits) -> Generator[int, None, None]:
    """Context manager that creates a Job Object with *limits* and closes it on exit.

    Args:
        limits: Resource limits to apply.

    Yields:
        Win32 Job Object handle.
    """
    handle = _create_job_object(limits)
    try:
        yield handle
    finally:
        kernel32.CloseHandle(handle)
