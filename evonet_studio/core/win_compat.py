"""Windows Cross-Platform Compatibility Layer for EvoNet-Studio & vietnamese-ai v31.3.0.

`vietnamese-ai==31.3.0` imports the Unix-only stdlib `resource` module at module scope inside
`vietnamese_ai.edge.native_inference` and `vietnamese_ai.benchmark.comparative_benchmark` solely to
read `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss`.

On Windows (where stdlib `resource` does not exist), this module installs a lightweight,
zero-dependency `resource` compatibility shim backed by Windows `psapi.GetProcessMemoryInfo` so
EvoNet-Studio boots and runs natively across Windows, macOS, and Linux.
"""

from __future__ import annotations

import ctypes
import importlib.util
import os
import sys
import types
from types import SimpleNamespace
from typing import Tuple


def _windows_process_rss_kb() -> int:
    """Return current process WorkingSetSize in KiB on Windows (0 on failure or non-Windows)."""
    if os.name != "nt":
        return 0
    try:
        class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = _PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
        handle = ctypes.windll.kernel32.GetCurrentProcess()  # type: ignore[attr-defined]
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(  # type: ignore[attr-defined]
            handle,
            ctypes.byref(counters),
            counters.cb,
        )
        if ok:
            return int(counters.WorkingSetSize // 1024)
    except Exception:
        pass
    return 0


def get_windows_memory_mb() -> Tuple[float, float]:
    """Return (ram_total_mb, ram_used_mb) on Windows via GlobalMemoryStatusEx, or (0.0, 0.0)."""
    if os.name != "nt":
        return 0.0, 0.0
    try:
        class _MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        st = _MEMORYSTATUSEX()
        st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):  # type: ignore[attr-defined]
            total_mb = float(st.ullTotalPhys) / (1024.0 * 1024.0)
            used_mb = float(st.ullTotalPhys - st.ullAvailPhys) / (1024.0 * 1024.0)
            return round(total_mb, 1), round(max(0.0, used_mb), 1)
    except Exception:
        pass
    return 0.0, 0.0


def build_windows_resource_module() -> types.ModuleType:
    """Build a minimal Unix `resource`-compatible module object for Windows runtimes."""
    mod = types.ModuleType("resource")
    mod.__doc__ = "Windows compatibility shim for Unix stdlib 'resource' (EvoNet-Studio)."
    mod.RUSAGE_SELF = 0  # type: ignore[attr-defined]
    mod.RUSAGE_CHILDREN = -1  # type: ignore[attr-defined]
    mod.RLIMIT_CPU = 0  # type: ignore[attr-defined]
    mod.RLIMIT_FSIZE = 1  # type: ignore[attr-defined]
    mod.RLIMIT_DATA = 2  # type: ignore[attr-defined]
    mod.RLIMIT_STACK = 3  # type: ignore[attr-defined]
    mod.RLIMIT_NOFILE = 7  # type: ignore[attr-defined]
    mod.RLIMIT_AS = 9  # type: ignore[attr-defined]
    mod.RLIM_INFINITY = -1  # type: ignore[attr-defined]

    def getrusage(_who: int = 0) -> SimpleNamespace:
        return SimpleNamespace(
            ru_utime=0.0,
            ru_stime=0.0,
            ru_maxrss=_windows_process_rss_kb(),
        )

    def getrlimit(_res: int) -> Tuple[int, int]:
        return (-1, -1)

    def setrlimit(_res: int, _limits: Tuple[int, int]) -> None:
        return None

    mod.getrusage = getrusage  # type: ignore[attr-defined]
    mod.getrlimit = getrlimit  # type: ignore[attr-defined]
    mod.setrlimit = setrlimit  # type: ignore[attr-defined]
    return mod


def ensure_windows_resource_shim() -> bool:
    """Install the Windows `resource` shim ONLY when stdlib `resource` is absent. Returns True if installed."""
    if "resource" in sys.modules:
        return False
    if importlib.util.find_spec("resource") is not None:
        return False
    sys.modules["resource"] = build_windows_resource_module()
    return True
