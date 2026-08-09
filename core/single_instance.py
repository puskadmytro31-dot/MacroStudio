"""
Kill whatever MacroStudio process was already running before this one,
tracked via a small PID file in APP_DIR — so a fresh launch (whether
`python main.py` or the built .exe) never ends up piling up alongside
old ones, instead of relying on remembering to close old windows first.
Old instances competing for the same global keyboard hook is exactly
what caused severe lag/hangs before this.

Safety: before terminating the recorded PID, its full executable path is
compared against sys.executable — the exact interpreter/exe this launch
is itself running as — so a coincidentally-reused PID belonging to some
unrelated process (even an unrelated python.exe) never gets killed.

Non-Windows / anything unexpected: never raises — worst case, an old
instance is simply left running, same as before this module existed.
"""

import ctypes
import os
import sys
from ctypes import wintypes

from .settings import APP_DIR

IS_WINDOWS = sys.platform.startswith("win")

_LOCK_PATH = os.path.join(APP_DIR, "instance.pid")

if IS_WINDOWS:
    _PROCESS_TERMINATE = 0x0001
    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]

    _kernel32.TerminateProcess.restype = wintypes.BOOL
    _kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]

    _kernel32.CloseHandle.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    _kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    _kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]


def _image_path(pid):
    handle = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        if not _kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return None
        return os.path.normcase(os.path.abspath(buf.value))
    finally:
        _kernel32.CloseHandle(handle)


def _terminate(pid):
    handle = _kernel32.OpenProcess(_PROCESS_TERMINATE, False, pid)
    if not handle:
        return
    try:
        _kernel32.TerminateProcess(handle, 0)
    finally:
        _kernel32.CloseHandle(handle)


def ensure_single_instance():
    """Call once, early in main(), before any hooks/windows are created."""
    if not IS_WINDOWS:
        return
    try:
        current_pid = os.getpid()
        previous_pid = None
        if os.path.exists(_LOCK_PATH):
            try:
                with open(_LOCK_PATH, "r", encoding="utf-8") as f:
                    previous_pid = int(f.read().strip())
            except (OSError, ValueError):
                previous_pid = None

        if previous_pid is not None and previous_pid != current_pid:
            own_path = os.path.normcase(os.path.abspath(sys.executable))
            if _image_path(previous_pid) == own_path:
                _terminate(previous_pid)

        os.makedirs(APP_DIR, exist_ok=True)
        with open(_LOCK_PATH, "w", encoding="utf-8") as f:
            f.write(str(current_pid))
    except Exception:
        pass
