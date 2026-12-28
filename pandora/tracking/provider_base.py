"""Common contract implemented by every Pandora face-tracking provider."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any

import numpy as np

from .face_frame import FaceFrame


class ProviderState(str, Enum):
    CREATED = "created"
    DISCOVERING = "discovering"
    READY = "ready"
    UNAVAILABLE = "unavailable"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass(slots=True)
class ProviderDiagnostics:
    name: str
    state: ProviderState
    available: bool
    message: str
    version: str = "unknown"
    runtime_path: str = ""
    model_path: str = ""
    load_ms: float = 0.0
    details: dict[str, Any] | None = None


class FaceTrackingProvider(ABC):
    """Stable lifecycle and frame-processing boundary for tracking engines."""

    name = "unknown"

    @abstractmethod
    def initialize(self) -> ProviderDiagnostics:
        raise NotImplementedError

    @abstractmethod
    def process(self, frame: np.ndarray) -> FaceFrame:
        raise NotImplementedError

    @abstractmethod
    def shutdown(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def diagnostics(self) -> ProviderDiagnostics:
        raise NotImplementedError
