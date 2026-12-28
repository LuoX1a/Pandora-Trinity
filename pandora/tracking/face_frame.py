"""Provider-neutral face tracking result used across Pandora."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class FaceFrame:
    """One face-tracking result independent of any third-party runtime."""

    timestamp: float
    available: bool = False
    detected: bool = False
    confidence: float = 0.0
    landmarks: list[tuple[float, float]] = field(default_factory=list)
    head_pose: tuple[float, float, float] | None = None
    inference_ms: float = 0.0
    provider: str = "none"
    message: str = "Tracking no inicializado"
    raw: Any = None
