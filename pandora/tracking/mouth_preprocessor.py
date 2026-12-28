"""Non-destructive preprocessing pipeline for the Pandora MOUTH camera.

The eye-tracking pipeline does not import or use this module.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(slots=True)
class MouthPreprocessSettings:
    enabled: bool = True
    auto_normalize: bool = True
    gamma: float = 0.85
    clahe_clip: float = 2.2
    denoise: int = 3
    sharpen: float = 0.65


class MouthPreprocessor:
    """Creates an enhanced copy suitable for future landmark detection."""

    def __init__(self) -> None:
        self._lut_cache: dict[float, np.ndarray] = {}

    def process(
        self, frame: np.ndarray, settings: MouthPreprocessSettings
    ) -> np.ndarray:
        if frame is None or frame.size == 0 or not settings.enabled:
            return frame

        gray = (
            cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if frame.ndim == 3
            else frame.copy()
        )

        if settings.auto_normalize:
            gray = self._percentile_normalize(gray)

        gray = self._apply_gamma(gray, settings.gamma)

        if settings.clahe_clip > 0.0:
            clahe = cv2.createCLAHE(
                clipLimit=max(0.1, float(settings.clahe_clip)),
                tileGridSize=(8, 8),
            )
            gray = clahe.apply(gray)

        denoise = max(0, int(settings.denoise))
        if denoise > 0:
            diameter = denoise * 2 + 1
            gray = cv2.bilateralFilter(
                gray, diameter, 18 + denoise * 3, 18 + denoise * 3
            )

        sharpen = max(0.0, float(settings.sharpen))
        if sharpen > 0.0:
            blurred = cv2.GaussianBlur(gray, (0, 0), 1.0)
            gray = cv2.addWeighted(
                gray, 1.0 + sharpen, blurred, -sharpen, 0
            )

        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    @staticmethod
    def _percentile_normalize(gray: np.ndarray) -> np.ndarray:
        low, high = np.percentile(gray, (2.0, 98.5))
        if high - low < 8.0:
            return gray.copy()
        scaled = (gray.astype(np.float32) - low) * (255.0 / (high - low))
        return np.clip(scaled, 0, 255).astype(np.uint8)

    def _apply_gamma(self, gray: np.ndarray, gamma: float) -> np.ndarray:
        gamma = min(3.0, max(0.2, float(gamma)))
        key = round(gamma, 3)
        lut = self._lut_cache.get(key)
        if lut is None:
            values = np.arange(256, dtype=np.float32) / 255.0
            lut = np.clip((values ** gamma) * 255.0, 0, 255).astype(np.uint8)
            self._lut_cache[key] = lut
        return cv2.LUT(gray, lut)
