"""Shared low-frequency GazeML semantic anchor for Pandora classic tracking.

GazeML is advisory only: the classic threshold/blob tracker remains authoritative.
A single shared runtime is serialized across both eyes so the anchor can run at
low frequency without duplicate model memory or CPU-thread contention.
"""
from __future__ import annotations

from pathlib import Path
import hashlib
import threading

from .gazeml_eye_backend import GazeMLEyeBackend


class GazeMLAnchorBackend:
    _shared_instances: dict[str, "GazeMLAnchorBackend"] = {}
    _shared_instances_lock = threading.Lock()

    def __init__(self, weights_source):
        self.backend = GazeMLEyeBackend(weights_source)
        self._infer_lock = threading.Lock()

    @classmethod
    def shared(cls, weights_source) -> "GazeMLAnchorBackend":
        if isinstance(weights_source, (bytes, bytearray, memoryview)):
            digest = hashlib.sha256(bytes(weights_source)).hexdigest()
            key = "bundle:" + digest
        else:
            key = str(Path(weights_source).resolve())
        with cls._shared_instances_lock:
            instance = cls._shared_instances.get(key)
            if instance is None:
                instance = cls(weights_source)
                cls._shared_instances[key] = instance
            return instance

    @property
    def ready(self):
        return bool(self.backend.ready)

    @property
    def last_error(self):
        return str(self.backend.last_error or "")

    def infer(self, roi_bgr, side: str):
        with self._infer_lock:
            return self.backend.infer(roi_bgr, side)

    def infer_batch(self, items):
        with self._infer_lock:
            return self.backend.infer_batch(items)
