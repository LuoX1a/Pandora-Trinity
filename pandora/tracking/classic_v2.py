"""Classic v2 pupil geometry helpers for Pandora's Wave.

The detector remains Pandora's own Classic pipeline. This module adds a small,
low-cost auto-threshold selector and ellipse-fit quality measurements inspired
by JEOresearch/EyeTracker's multi-threshold pupil fitter (MIT, 2024).

No neural model is required and no camera-specific assumptions are made, so the
same code can be used with legacy IVY ESP32-S3 Sense streams and future USB UVC
cameras.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

import cv2
import numpy as np


@dataclass(frozen=True)
class EllipseMetrics:
    ellipse: tuple | None
    contour_match: float = 0.0
    fill_ratio: float = 0.0
    aspect: float = 0.0


@dataclass(frozen=True)
class ThresholdCandidate:
    threshold: int
    score: float
    contour_match: float
    fill_ratio: float
    aspect: float
    area_ratio: float
    center: tuple[float, float] | None
    ellipse: tuple | None


def _clamp01(value: float) -> float:
    return float(max(0.0, min(1.0, float(value))))


def ellipse_metrics(contour, image_shape) -> EllipseMetrics:
    """Return contour/ellipse agreement using only a local scratch crop.

    1.5.4 keeps the JEO-style geometry but avoids allocating several full-ROI
    masks for every candidate.  The fitted ellipse is still expressed in the
    caller's coordinates; only the temporary comparison buffers are cropped.
    """
    if contour is None or len(contour) < 5:
        return EllipseMetrics(None)
    try:
        ellipse = cv2.fitEllipse(contour)
    except cv2.error:
        return EllipseMetrics(None)

    height, width = int(image_shape[0]), int(image_shape[1])
    if height <= 0 or width <= 0:
        return EllipseMetrics(None)

    minor, major = float(ellipse[1][0]), float(ellipse[1][1])
    longest = max(minor, major, 1.0)
    shortest = max(1.0, min(minor, major))
    aspect = _clamp01(shortest / longest)

    stroke = max(2, int(round(min(height, width) / 70.0)))
    bx, by, bw, bh = cv2.boundingRect(contour)
    ecx, ecy = float(ellipse[0][0]), float(ellipse[0][1])
    erx, ery = max(1.0, minor * 0.5), max(1.0, major * 0.5)
    pad = stroke + 3
    x0 = max(0, int(math.floor(min(float(bx), ecx - erx))) - pad)
    y0 = max(0, int(math.floor(min(float(by), ecy - ery))) - pad)
    x1 = min(width, int(math.ceil(max(float(bx + bw), ecx + erx))) + pad)
    y1 = min(height, int(math.ceil(max(float(by + bh), ecy + ery))) + pad)
    if x1 <= x0 or y1 <= y0:
        return EllipseMetrics(ellipse, aspect=aspect)

    local_h, local_w = y1 - y0, x1 - x0
    shifted = contour.copy()
    shifted[:, 0, 0] -= x0
    shifted[:, 0, 1] -= y0
    local_ellipse = ((ecx - x0, ecy - y0), ellipse[1], ellipse[2])

    contour_mask = np.zeros((local_h, local_w), dtype=np.uint8)
    cv2.drawContours(contour_mask, [shifted], -1, 255, 1)
    ellipse_border = np.zeros_like(contour_mask)
    cv2.ellipse(ellipse_border, local_ellipse, 255, stroke)
    overlap = cv2.bitwise_and(contour_mask, ellipse_border)
    border_pixels = int(cv2.countNonZero(contour_mask))
    contour_match = (
        float(cv2.countNonZero(overlap)) / float(border_pixels)
        if border_pixels > 0 else 0.0
    )

    component_mask = np.zeros_like(contour_mask)
    cv2.drawContours(component_mask, [shifted], -1, 255, -1)
    ellipse_fill = np.zeros_like(contour_mask)
    cv2.ellipse(ellipse_fill, local_ellipse, 255, -1)
    ellipse_area = int(cv2.countNonZero(ellipse_fill))
    filled = int(cv2.countNonZero(cv2.bitwise_and(component_mask, ellipse_fill)))
    fill_ratio = float(filled) / float(ellipse_area) if ellipse_area > 0 else 0.0

    return EllipseMetrics(
        ellipse=ellipse,
        contour_match=_clamp01(contour_match),
        fill_ratio=_clamp01(fill_ratio),
        aspect=aspect,
    )


def darkest_patch(gray: np.ndarray, last_center: tuple[float, float] | None = None):
    """Find a stable dark *area* rather than a single darkest pixel.

    A box filter makes this considerably cheaper than nested sparse loops and
    less sensitive to JPEG speckles, eyelashes or one dead pixel.
    """
    if gray is None or gray.ndim != 2 or gray.size < 64:
        return None
    h, w = gray.shape[:2]
    shortest = max(1, min(h, w))
    patch = max(5, int(round(shortest * 0.065)))
    if patch % 2 == 0:
        patch += 1

    mean_map = cv2.boxFilter(
        gray.astype(np.float32), -1, (patch, patch), normalize=True,
        borderType=cv2.BORDER_REPLICATE,
    )

    # Avoid the ROI edge/headset border. Once locked, prefer a local search near
    # the previous pupil; this prevents a dark eyelash/corner from stealing the
    # threshold reference during normal gaze.
    margin = max(patch // 2 + 1, int(round(shortest * 0.045)))
    search_mask = np.zeros((h, w), dtype=np.uint8)
    if w > 2 * margin and h > 2 * margin:
        search_mask[margin:h-margin, margin:w-margin] = 255
    else:
        search_mask[:, :] = 255

    if last_center is not None:
        cx, cy = float(last_center[0]), float(last_center[1])
        radius = max(18, int(round(shortest * 0.38)))
        local = np.zeros_like(search_mask)
        cv2.circle(local, (int(round(cx)), int(round(cy))), radius, 255, -1)
        local = cv2.bitwise_and(local, search_mask)
        if np.count_nonzero(local) >= max(16, patch * patch):
            search_mask = local

    masked = mean_map.copy()
    masked[search_mask == 0] = np.inf
    flat = int(np.argmin(masked))
    cy, cx = np.unravel_index(flat, masked.shape)
    value = float(mean_map[cy, cx])
    return (float(cx), float(cy)), value


def _candidate_for_threshold(
    gray: np.ndarray,
    threshold: int,
    dark_center: tuple[float, float],
    last_center: tuple[float, float] | None,
) -> ThresholdCandidate | None:
    h, w = gray.shape[:2]
    roi_area = float(max(1, h * w))
    _, binary = cv2.threshold(gray, int(threshold), 255, cv2.THRESH_BINARY_INV)

    # JEO masks around its darkest point. Pandora already has a user ROI, so a
    # scale-aware local window is enough and avoids headset/lens corners.
    local = np.zeros_like(binary)
    radius = max(18, int(round(min(h, w) * 0.48)))
    cv2.circle(
        local,
        (int(round(dark_center[0])), int(round(dark_center[1]))),
        radius,
        255,
        -1,
    )
    binary = cv2.bitwise_and(binary, local)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))

    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: ThresholdCandidate | None = None
    for contour in contours:
        area = float(cv2.contourArea(contour))
        area_ratio = area / roi_area
        if area_ratio < 0.0015 or area_ratio > 0.11 or len(contour) < 5:
            continue
        bx, by, bw, bh = cv2.boundingRect(contour)
        if bw < 3 or bh < 3:
            continue
        rect_aspect = min(float(bw), float(bh)) / max(1.0, max(float(bw), float(bh)))
        if rect_aspect < 0.24:
            continue

        metrics = ellipse_metrics(contour, binary.shape)
        if metrics.ellipse is None:
            continue
        center = (float(metrics.ellipse[0][0]), float(metrics.ellipse[0][1]))

        # Mild area prior: broad enough for different eyes and optics, but gives
        # tiny noise and giant eyelid shadows less influence.
        ideal = 0.025
        area_score = math.exp(-0.5 * ((area_ratio - ideal) / 0.030) ** 2)
        temporal = 0.5
        if last_center is not None:
            dist = math.hypot(center[0] - last_center[0], center[1] - last_center[1])
            sigma = max(8.0, min(h, w) * 0.18)
            temporal = math.exp(-0.5 * (dist / sigma) ** 2)

        score = (
            metrics.contour_match * 0.44
            + metrics.fill_ratio * 0.30
            + metrics.aspect * 0.10
            + _clamp01(area_score) * 0.07
            + _clamp01(temporal) * 0.09
        )
        candidate = ThresholdCandidate(
            threshold=int(threshold),
            score=_clamp01(score),
            contour_match=metrics.contour_match,
            fill_ratio=metrics.fill_ratio,
            aspect=metrics.aspect,
            area_ratio=area_ratio,
            center=center,
            ellipse=metrics.ellipse,
        )
        if best is None or candidate.score > best.score:
            best = candidate
    return best


def select_auto_threshold(
    gray: np.ndarray,
    *,
    previous_threshold: int = 120,
    legacy_threshold: int = 120,
    last_center: tuple[float, float] | None = None,
    offsets: Iterable[int] = (5, 15, 25),
):
    """Evaluate JEO-style strict/medium/relaxed thresholds plus Pandora legacy.

    Returns a diagnostic dict or None. The previous threshold is included as a
    hysteresis candidate; when it is nearly as good as the winner it is kept to
    avoid frame-to-frame threshold chatter.
    """
    if gray is None or getattr(gray, "size", 0) < 64:
        return None

    # Auto TH is an intensity decision, not a high-resolution segmentation
    # pass.  Analyse a compact copy when the ROI is large; the selected gray
    # threshold remains valid at native resolution while contour work becomes
    # substantially cheaper for ESP and future UVC cameras.
    work = gray
    work_center = last_center
    h0, w0 = gray.shape[:2]
    max_dim = max(h0, w0)
    analysis_scale = 1.0
    if max_dim > 144:
        analysis_scale = 144.0 / float(max_dim)
        nw = max(24, int(round(w0 * analysis_scale)))
        nh = max(24, int(round(h0 * analysis_scale)))
        work = cv2.resize(gray, (nw, nh), interpolation=cv2.INTER_AREA)
        if last_center is not None:
            work_center = (float(last_center[0]) * analysis_scale, float(last_center[1]) * analysis_scale)

    dark = darkest_patch(work, last_center=work_center)
    if dark is None:
        return None
    dark_center, dark_mean = dark
    base = int(round(dark_mean))

    values = [base + int(offset) for offset in offsets]
    values.extend([int(legacy_threshold), int(previous_threshold)])
    values = sorted({max(8, min(220, int(v))) for v in values})

    candidates = []
    for value in values:
        item = _candidate_for_threshold(work, value, dark_center, work_center)
        if item is not None:
            candidates.append(item)
    if not candidates:
        return {
            "threshold": int(previous_threshold),
            "target": int(previous_threshold),
            "score": 0.0,
            "dark_mean": float(dark_mean),
            "dark_center": dark_center,
            "candidates": [],
            "reason": "no_ellipse_candidate",
            "analysis_scale": float(analysis_scale),
        }

    candidates.sort(key=lambda item: item.score, reverse=True)
    best = candidates[0]
    current = next((c for c in candidates if c.threshold == int(previous_threshold)), None)
    # A 3.5-point margin is enough to prevent visible threshold chatter without
    # blocking real lighting changes.
    if current is not None and current.score >= best.score - 0.035:
        chosen = current
        reason = "hysteresis"
    else:
        chosen = best
        reason = "best_ellipse"

    return {
        "threshold": int(chosen.threshold),
        "target": int(best.threshold),
        "score": float(chosen.score),
        "dark_mean": float(dark_mean),
        "dark_center": dark_center,
        "reason": reason,
        "analysis_scale": float(analysis_scale),
        "contour_match": float(chosen.contour_match),
        "fill_ratio": float(chosen.fill_ratio),
        "aspect": float(chosen.aspect),
        "candidates": [
            {
                "threshold": int(c.threshold),
                "score": float(c.score),
                "contour_match": float(c.contour_match),
                "fill_ratio": float(c.fill_ratio),
                "aspect": float(c.aspect),
                "area_ratio": float(c.area_ratio),
            }
            for c in candidates
        ],
    }
