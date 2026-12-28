"""MOUTH dual-frame pipeline used by Pandora Alpha 2.

The eye tracker never imports this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import cv2
import numpy as np

from .mouth_preprocessor import MouthPreprocessor, MouthPreprocessSettings


@dataclass(slots=True)
class MouthFramePacket:
    original: np.ndarray
    preview: np.ndarray
    tracking: np.ndarray
    tracking_roi: Optional[tuple[int, int, int, int]]
    scale_x: float = 1.0
    scale_y: float = 1.0


class MouthTrackingPipeline:
    """Separates the user preview from the image sent to a tracker backend."""

    def __init__(self) -> None:
        self.preprocessor = MouthPreprocessor()

    def process(
        self,
        frame: np.ndarray,
        settings: MouthPreprocessSettings,
        roi: Optional[tuple[int, int, int, int]] = None,
        tracking_size: tuple[int, int] = (320, 256),
    ) -> MouthFramePacket:
        enhanced = self.preprocessor.process(frame, settings)
        tracking = enhanced
        valid_roi = self._clamp_roi(roi, frame.shape[1], frame.shape[0])
        if valid_roi is not None:
            x, y, w, h = valid_roi
            tracking = enhanced[y:y + h, x:x + w].copy()

        source_h, source_w = tracking.shape[:2]
        target_w, target_h = tracking_size
        if source_w > 0 and source_h > 0:
            tracking = cv2.resize(
                tracking,
                (target_w, target_h),
                interpolation=cv2.INTER_CUBIC if target_w > source_w else cv2.INTER_AREA,
            )
        return MouthFramePacket(
            original=frame,
            preview=enhanced,
            tracking=tracking,
            tracking_roi=valid_roi,
            scale_x=target_w / max(1.0, float(source_w)),
            scale_y=target_h / max(1.0, float(source_h)),
        )

    @staticmethod
    def _clamp_roi(roi, frame_w: int, frame_h: int):
        if roi is None:
            return None
        x, y, w, h = (int(v) for v in roi)
        if w < 12 or h < 8:
            return None
        # Small margin keeps the lips inside the crop during fast gestures.
        mx = max(4, int(w * 0.08))
        my = max(4, int(h * 0.10))
        x0 = max(0, x - mx)
        y0 = max(0, y - my)
        x1 = min(frame_w, x + w + mx)
        y1 = min(frame_h, y + h + my)
        return x0, y0, max(1, x1 - x0), max(1, y1 - y0)
