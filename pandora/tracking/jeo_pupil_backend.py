"""Pandora IVY pupil detector derived from JEOresearch/EyeTracker.

Only the pupil/iris ellipse fitting path is retained. Pandora already owns the
camera transport, ROI, calibration, smoothing, OSC, UI and blink state.

Upstream: https://github.com/JEOresearch/EyeTracker
License: MIT, Copyright (c) 2024 JEOresearch

Pandora adaptation notes:
- Works directly on Pandora's user ROI; no forced 640x480 resize.
- Keeps JEO's darkest-area -> multiple thresholds -> contour -> ellipse idea.
- Threshold is adaptive to the darkest local pixel. ``threshold_offset`` is the
  only exposed tuning control.
- Returns mask/contour/ellipse data so Pandora can render diagnostics directly
  over the eye preview.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple
import math

import cv2
import numpy as np


Ellipse = Tuple[Tuple[float, float], Tuple[float, float], float]


@dataclass
class JeoPupilResult:
    found: bool
    center: Optional[Tuple[float, float]] = None
    ellipse: Optional[Ellipse] = None
    contour: Optional[np.ndarray] = None
    mask: Optional[np.ndarray] = None
    darkest_point: Optional[Tuple[int, int]] = None
    threshold_value: int = 0
    threshold_offset: int = 0
    confidence: float = 0.0
    area: float = 0.0
    aspect: float = 0.0
    fill_ratio: float = 0.0
    contour_match: float = 0.0


class JeoPupilDetector:
    """Small stateless-ish pupil detector for an already-cropped eye ROI."""

    def __init__(self):
        self.last_result: Optional[JeoPupilResult] = None

    @staticmethod
    def _gray(image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return image
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    @staticmethod
    def _darkest_area(gray: np.ndarray) -> Tuple[int, int]:
        """JEO-style sparse block search, scaled to the current ROI."""
        h, w = gray.shape[:2]
        if h < 8 or w < 8:
            return max(0, w // 2), max(0, h // 2)

        # Original JEO values target 640x480. Scale down for IVY ROIs.
        base = max(8, int(round(min(w, h) * 0.12)))
        search = min(base, max(4, min(w, h) // 3))
        outer_step = max(2, search // 2)
        inner_step = max(1, search // 4)
        margin = max(2, min(search, min(w, h) // 6))

        best_sum = None
        best = (w // 2, h // 2)
        y_stop = max(margin + 1, h - margin)
        x_stop = max(margin + 1, w - margin)

        if margin >= search and x_stop > margin and y_stop > margin:
            # Evaluate the identical sparse lattice in one reduction. All
            # patches here contain the same number of pixels, so the minimum
            # sum and minimum mean have the same first row-major index.
            windows = np.lib.stride_tricks.sliding_window_view(gray, (search, search))
            blocks = windows[margin:y_stop:outer_step, margin:x_stop:outer_step,
                             ::inner_step, ::inner_step]
            scores = blocks.sum(axis=(-2,-1),dtype=np.int64)
            iy,ix = np.unravel_index(int(scores.argmin()),scores.shape)
            return int(margin+ix*outer_step+search//2), int(margin+iy*outer_step+search//2)

        for y in range(margin, y_stop, outer_step):
            for x in range(margin, x_stop, outer_step):
                x2 = min(w, x + search)
                y2 = min(h, y + search)
                patch = gray[y:y2:inner_step, x:x2:inner_step]
                if patch.size == 0:
                    continue
                score = int(np.sum(patch, dtype=np.int64)) / float(patch.size)
                if best_sum is None or score < best_sum:
                    best_sum = score
                    best = ((x + x2) // 2, (y + y2) // 2)
        return best

    @staticmethod
    def _mask_near_point(binary: np.ndarray, center: Tuple[int, int]) -> np.ndarray:
        """JEO masks away unrelated dark regions around the pupil candidate."""
        h, w = binary.shape[:2]
        size = int(round(min(w, h) * 0.78))
        size = max(24, min(size, max(w, h)))
        half = size // 2
        cx, cy = center
        x0, x1 = max(0, cx - half), min(w, cx + half)
        y0, y1 = max(0, cy - half), min(h, cy + half)
        out = np.zeros_like(binary)
        out[y0:y1, x0:x1] = binary[y0:y1, x0:x1]
        return out

    @staticmethod
    def _pupil_contour(contours, roi_area: int, darkest_point: Tuple[int, int]) -> Optional[np.ndarray]:
        """Choose the plausible blob tied to JEO's darkest pupil seed.

        Upstream JEO can safely keep the largest contour because its camera crop is
        already tightly normalized around the eye. IVY's user ROI can still contain
        eyebrow/forehead shadows. Prefer the contour that actually contains the
        darkest seed, then fall back to the nearest plausible contour.
        """
        plausible = []
        min_area = max(8.0, roi_area * 0.0012)
        max_area = roi_area * 0.22
        dx0, dy0 = darkest_point

        for contour in contours:
            area = float(cv2.contourArea(contour))
            if area < min_area or area > max_area or len(contour) < 5:
                continue
            x, y, w, h = cv2.boundingRect(contour)
            if w <= 0 or h <= 0:
                continue
            ratio = max(w, h) / max(1.0, min(w, h))
            if ratio > 3.0:
                continue

            moments = cv2.moments(contour)
            if abs(moments.get("m00", 0.0)) > 1e-6:
                cx = moments["m10"] / moments["m00"]
                cy = moments["m01"] / moments["m00"]
            else:
                cx, cy = x + w * 0.5, y + h * 0.5
            distance = math.hypot(cx - dx0, cy - dy0)
            contains = cv2.pointPolygonTest(contour, (float(dx0), float(dy0)), False) >= 0
            plausible.append((contains, distance, -area, contour))

        if not plausible:
            return None
        plausible.sort(key=lambda item: (not item[0], item[1], item[2]))
        return plausible[0][3]

    @staticmethod
    def _ellipse_metrics(mask: np.ndarray, contour: np.ndarray, ellipse: Ellipse):
        h, w = mask.shape[:2]
        ellipse_fill = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(ellipse_fill, ellipse, 255, -1)
        ellipse_area = cv2.countNonZero(ellipse_fill)
        if ellipse_area <= 0:
            return 0.0, 0.0

        covered = cv2.countNonZero(cv2.bitwise_and(mask,ellipse_fill))
        fill_ratio = covered / float(ellipse_area)

        contour_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(contour_mask, [contour], -1, 255, 1)
        ellipse_edge = np.zeros((h, w), dtype=np.uint8)
        thickness = max(2, int(round(min(w, h) * 0.025)))
        cv2.ellipse(ellipse_edge, ellipse, 255, thickness)
        border = cv2.countNonZero(contour_mask)
        overlap = cv2.countNonZero(cv2.bitwise_and(contour_mask,ellipse_edge))
        contour_match = overlap / float(border) if border else 0.0
        return float(fill_ratio), float(contour_match)

    @staticmethod
    def _confidence(
        ellipse: Ellipse,
        area: float,
        roi_area: int,
        fill_ratio: float,
        contour_match: float,
    ) -> Tuple[float, float]:
        (_, _), (a, b), _ = ellipse
        major = max(float(a), float(b), 1.0)
        minor = max(1.0, min(float(a), float(b)))
        aspect = minor / major

        # Pupil size varies strongly with angle/person. Only reject extremes;
        # avoid teaching the score a single "correct" pupil size.
        area_ratio = area / max(1.0, float(roi_area))
        if area_ratio < 0.001 or area_ratio > 0.22:
            size_score = 0.0
        elif area_ratio < 0.004:
            size_score = area_ratio / 0.004
        elif area_ratio > 0.12:
            size_score = max(0.0, 1.0 - (area_ratio - 0.12) / 0.10)
        else:
            size_score = 1.0

        score = (
            0.36 * np.clip(fill_ratio, 0.0, 1.0)
            + 0.34 * np.clip(contour_match, 0.0, 1.0)
            + 0.20 * np.clip(aspect / 0.55, 0.0, 1.0)
            + 0.10 * size_score
        )
        return float(np.clip(score, 0.0, 1.0)), float(aspect)

    def detect(self, roi_image: np.ndarray, threshold_offset: int = 15) -> JeoPupilResult:
        if roi_image is None or roi_image.size == 0:
            return JeoPupilResult(found=False)

        gray = self._gray(roi_image)
        h, w = gray.shape[:2]
        if h < 12 or w < 12:
            return JeoPupilResult(found=False)

        darkest = self._darkest_area(gray)
        darkest_value = int(gray[darkest[1], darkest[0]])
        base = int(np.clip(threshold_offset, 5, 40))
        offsets = sorted(set([
            max(2, base - 10),
            base,
            min(55, base + 10),
        ]))

        roi_area = int(w * h)
        best: Optional[JeoPupilResult] = None

        for offset in offsets:
            threshold_value = int(np.clip(darkest_value + offset, 0, 255))
            _, binary = cv2.threshold(gray, threshold_value, 255, cv2.THRESH_BINARY_INV)
            binary = self._mask_near_point(binary, darkest)

            # Original JEO uses dilation. IVY is lower resolution, so scale the
            # kernel rather than hard-code 5x5/2 iterations.
            k = 5 if min(w, h) >= 90 else 3
            kernel = np.ones((k, k), dtype=np.uint8)
            dilated = cv2.dilate(binary, kernel, iterations=1)

            contours, _ = cv2.findContours(
                dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            contour = self._pupil_contour(contours, roi_area, darkest)
            if contour is None:
                continue

            try:
                ellipse = cv2.fitEllipse(contour)
            except cv2.error:
                continue

            fill_ratio, contour_match = self._ellipse_metrics(dilated, contour, ellipse)
            area = float(cv2.contourArea(contour))
            confidence, aspect = self._confidence(
                ellipse, area, roi_area, fill_ratio, contour_match
            )

            result = JeoPupilResult(
                found=confidence >= 0.26,
                center=(float(ellipse[0][0]), float(ellipse[0][1])),
                ellipse=ellipse,
                contour=contour,
                mask=dilated,
                darkest_point=darkest,
                threshold_value=threshold_value,
                threshold_offset=offset,
                confidence=confidence,
                area=area,
                aspect=aspect,
                fill_ratio=fill_ratio,
                contour_match=contour_match,
            )

            if best is None or result.confidence > best.confidence:
                best = result

        if best is None:
            # Preserve a useful debug mask at the medium threshold.
            threshold_value = int(np.clip(darkest_value + base, 0, 255))
            _, binary = cv2.threshold(gray, threshold_value, 255, cv2.THRESH_BINARY_INV)
            binary = self._mask_near_point(binary, darkest)
            best = JeoPupilResult(
                found=False,
                mask=binary,
                darkest_point=darkest,
                threshold_value=threshold_value,
                threshold_offset=base,
            )

        self.last_result = best
        return best
