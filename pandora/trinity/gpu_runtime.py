"""Make wheel-bundled CUDA libraries visible to cuDNN's dynamic subloaders."""
from __future__ import annotations
import os
from pathlib import Path
import sys
import threading

_lock = threading.Lock()
_handles = []
_configured = False


def configure_gpu_runtime():
    global _configured
    if sys.platform != 'win32':
        return
    with _lock:
        if _configured:
            return
        bins = []
        # Support both the active Python venv and packaged _internal/nvidia layouts.
        candidates = [
            Path(sys.prefix) / 'Lib' / 'site-packages' / 'nvidia',
            Path(getattr(sys, '_MEIPASS', sys.prefix)) / 'nvidia',
            Path(sys.executable).resolve().parent / '_internal' / 'nvidia',
        ]
        for root in candidates:
            if root.is_dir():
                bins = sorted(path for path in root.glob('*/bin') if path.is_dir())
                if bins:
                    break
        for path in bins:
            _handles.append(os.add_dll_directory(str(path)))
        # cuDNN loads engines and NVRTC dependencies dynamically. Preloading
        # cudnn64 alone does not give these subloaders a PATH search location.
        if bins:
            os.environ['PATH'] = os.pathsep.join(map(str, bins)) + os.pathsep + os.environ.get('PATH', '')
        _configured = True
