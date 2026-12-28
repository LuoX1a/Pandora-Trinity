"""Standalone Classic component scoring. Same arithmetic as the IVY Classic branch."""
import math
from typing import Tuple


def _clamp01(v: float) -> float:
    return float(max(0.0, min(1.0, float(v))))


def classic_score(
    *, area: float, bw: int, bh: int, bx: int, by: int,
    center: Tuple[float, float], roi_w: int, roi_h: int,
    circularity: float, solidity: float, darkness_score: float,
    last_center=None, recent_area=None, locked_frames: int = 0,
) -> float:
    roi_area = max(1.0, float(roi_w * roi_h))
    area_ratio = float(area) / roi_area
    if area < 8 or area_ratio < 0.0007 or area_ratio > 0.16:
        return 0.0
    if bw <= 0 or bh <= 0:
        return 0.0

    margin = max(4, min(10, int(round(min(roi_w, roi_h) * 0.05))))
    if (
        bx <= margin or by <= margin or
        bx + bw >= roi_w - margin or by + bh >= roi_h - margin
    ):
        return 0.0

    aspect = min(bw, bh) / max(bw, bh)
    fill = float(area) / max(1.0, float(bw * bh))
    if aspect < 0.22 or fill < 0.18 or solidity < 0.40:
        return 0.0

    ideal_area = (
        float(recent_area) if recent_area is not None and recent_area > 0
        else roi_area * 0.015
    )
    area_score = min(float(area), ideal_area) / max(float(area), ideal_area, 1.0)
    roundness = _clamp01((float(circularity) - 0.08) / 0.72)
    solidity_score = _clamp01((float(solidity) - 0.40) / 0.60)
    shape = (
        _clamp01(aspect) * 0.28 +
        _clamp01(fill) * 0.18 +
        roundness * 0.34 +
        solidity_score * 0.20
    )

    cx, cy = center
    nx = cx / max(1.0, roi_w)
    ny = cy / max(1.0, roi_h)
    radial = (((nx - 0.5) / 0.54) ** 2 + ((ny - 0.5) / 0.50) ** 2) ** 0.5
    center_score = max(0.0, 1.0 - max(0.0, radial - 0.55) / 0.45)

    temporal = 0.55
    jump_penalty = 1.0
    if last_center is not None:
        dist = math.hypot(cx - float(last_center[0]), cy - float(last_center[1]))
        max_dist = max(14.0, min(roi_w, roi_h) * 0.28)
        hard_jump = max(28.0, min(roi_w, roi_h) * 0.48)
        temporal = max(0.0, 1.0 - dist / max_dist)
        if dist > hard_jump and locked_frames > 3:
            jump_penalty = 0.05

    score = (
        shape * 0.28 + area_score * 0.14 + temporal * 0.31 +
        center_score * 0.11 + _clamp01(darkness_score) * 0.16
    ) * jump_penalty
    return _clamp01(score)

