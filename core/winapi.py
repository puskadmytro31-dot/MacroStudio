"""
Small Windows-only cosmetic/identity helpers. Every function is a
best-effort no-op on non-Windows platforms — never raises, never blocks
startup.
"""

import sys

IS_WINDOWS = sys.platform.startswith("win")

# DWMWA_USE_IMMERSIVE_DARK_MODE: 20 on Windows 11 / recent Windows 10,
# 19 on some earlier Windows 10 builds. Trying both is harmless — DWM
# simply ignores the attribute it doesn't recognize.
_DWMWA_CANDIDATES = (20, 19)


def set_app_user_model_id(app_id: str = "MacroStudio.App"):
    """Tell Windows this process has its own taskbar identity, separate
    from python.exe / pythonw.exe.

    Without this, running via `python main.py` makes Windows group the
    taskbar button under the Python interpreter's generic icon instead
    of the app's own icon — this call (plus QApplication.setWindowIcon)
    fixes that. Must be called *before* any window is created/shown,
    ideally right at the start of main(). No-op on non-Windows."""
    if not IS_WINDOWS:
        return
    try:
        import ctypes
        fn = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        # Explicit argtypes/restype — without them ctypes falls back to
        # a bare c_int for anything it isn't told about, which is wrong
        # here on 64-bit Windows and can corrupt the call's stack/ABI
        # instead of just raising a catchable Python exception (same
        # class of bug already hit and fixed for the low-level hooks in
        # input_blocker.py).
        fn.argtypes = [ctypes.c_wchar_p]
        fn.restype = ctypes.c_long
        fn(app_id)
    except Exception:
        pass


def apply_dark_title_bar(window):
    """window: any QWidget with a native top-level handle (call after
    the window has been shown at least once, so winId() is valid)."""
    if not IS_WINDOWS:
        return
    try:
        import ctypes
        hwnd = int(window.winId())
        value = ctypes.c_int(1)
        fn = ctypes.windll.dwmapi.DwmSetWindowAttribute
        # Same reasoning as above: HWND is pointer-sized. Left
        # undeclared, ctypes would pass it as a 32-bit c_int, which is
        # a real crash risk on 64-bit Windows rather than a safely
        # caught Python exception — this try/except can only protect
        # against the latter.
        fn.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        fn.restype = ctypes.c_long
        for attr in _DWMWA_CANDIDATES:
            fn(hwnd, attr, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass  # best-effort only — never let a theming tweak crash the app
