"""Pandora’s Wave 1.5 entry point."""
from __future__ import annotations

import ctypes
import os
import sys


def _enable_windows_dpi_awareness() -> None:
    """Opt into modern Windows DPI handling before Qt or any UI module loads."""
    if sys.platform != "win32":
        return

    # Windows 10 Creators Update+: Per-Monitor V2.  The numeric context value
    # -4 is DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2.
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        setter = user32.SetProcessDpiAwarenessContext
        setter.argtypes = [ctypes.c_void_p]
        setter.restype = ctypes.c_bool
        if setter(ctypes.c_void_p(-4)):
            return
    except Exception:
        pass

    # Windows 8.1 fallback: PROCESS_PER_MONITOR_DPI_AWARE = 2.
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        setter = shcore.SetProcessDpiAwareness
        setter.argtypes = [ctypes.c_int]
        setter.restype = ctypes.c_long
        if setter(2) == 0:
            return
    except Exception:
        pass

    # Vista/7 fallback.
    try:
        ctypes.WinDLL("user32", use_last_error=True).SetProcessDPIAware()
    except Exception:
        pass


_enable_windows_dpi_awareness()
os.environ.setdefault("OPENBLAS_NUM_THREADS","1")

# Three decoders, two eye workers and Babble already run concurrently.
# Avoid a separate 24-thread OpenCV pool competing with the Qt event loop.
import cv2
cv2.setNumThreads(1)

from pandora.core.application import PandoraApplication


def main() -> int:
    return PandoraApplication().run()


if __name__ == "__main__":
    raise SystemExit(main())
