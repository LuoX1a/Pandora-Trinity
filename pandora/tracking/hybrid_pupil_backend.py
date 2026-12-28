"""Pandora IVY Hybrid pupil detector: Classic candidate selection + JEO ellipse refinement.

The detector intentionally keeps Pandora's proven Classic behavior as the
*authority* for deciding which dark component can be a pupil, then applies the
JEOresearch/EyeTracker ellipse-quality ideas to refine and validate that
candidate.

Important behavior:
- User ROI remains authoritative.
- User "Umbral" is an absolute grayscale threshold and is always evaluated.
- JEO-style automatic thresholds around a dark-area estimate are additional
  hypotheses; they never blindly replace the user's value.
- Border-touching components are hard rejected.
- Area, aspect, fill, circularity, solidity, centrality, darkness, temporal
  continuity and recent pupil size all contribute to selection.
- The previous pupil position constrains the dark-area search after lock, so a
  darker headset/lens edge cannot easily steal tracking.
- Multiple thresholds that agree on the same pupil reinforce each other.
- The final contour is refined with cv2.fitEllipse and JEO-style contour/ellipse
  agreement metrics.

JEO upstream inspiration: https://github.com/JEOresearch/EyeTracker
License: MIT, Copyright (c) 2024 JEOresearch
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Optional, Tuple, List

import cv2
import numpy as np

Ellipse = Tuple[Tuple[float, float], Tuple[float, float], float]


def _clamp01(v: float) -> float:
    return float(max(0.0, min(1.0, float(v))))


@dataclass
class HybridCandidate:
    threshold: int
    score: float
    classic_score: float
    jeo_score: float
    manual_score: float
    area: float
    area_ratio: float
    bbox: Tuple[int, int, int, int]
    center: Tuple[float, float]
    contour: np.ndarray
    ellipse: Optional[Ellipse]
    circularity: float
    solidity: float
    darkness_score: float
    contour_match: float
    fill_ratio: float
    ellipse_aspect: float
    mean_intensity: float
    support: int = 1


@dataclass
class HybridPupilResult:
    found: bool
    center: Optional[Tuple[float, float]] = None
    ellipse: Optional[Ellipse] = None
    contour: Optional[np.ndarray] = None
    mask: Optional[np.ndarray] = None
    darkest_point: Optional[Tuple[int, int]] = None
    threshold_value: int = 0
    manual_threshold: int = 0
    confidence: float = 0.0
    classic_score: float = 0.0
    jeo_score: float = 0.0
    area: float = 0.0
    area_ratio: float = 0.0
    circularity: float = 0.0
    solidity: float = 0.0
    aspect: float = 0.0
    fill_ratio: float = 0.0
    contour_match: float = 0.0
    support: int = 0
    candidate_count: int = 0
    runner_up_score: float = 0.0
    border_rejected: int = 0
    reason: str = ""
    tested_thresholds: List[int] = field(default_factory=list)


class HybridPupilDetector:
    """Stateless geometry detector; temporal state is passed in by EyePanel."""

    def __init__(self):
        self.last_result: Optional[HybridPupilResult] = None

    @staticmethod
    def _gray(image: np.ndarray) -> np.ndarray:
        if image.ndim == 2:
            return image.astype(np.uint8, copy=False)
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    @staticmethod
    def _anatomical_mask(w: int, h: int) -> np.ndarray:
        # Same conservative fallback geometry used by the proven Classic path.
        mask = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(
            mask,
            (w // 2, h // 2),
            (max(3, int(w * 0.46)), max(3, int(h * 0.43))),
            0, 0, 360, 255, -1,
        )
        return mask

    @staticmethod
    def _darkest_patch(gray: np.ndarray, last_center=None):
        """Find a dark *area*, preferring the last pupil neighborhood after lock."""
        h, w = gray.shape[:2]
        shortest = max(1, min(h, w))
        patch = max(5, int(round(shortest * 0.065)))
        if patch % 2 == 0:
            patch += 1
        mean_map = cv2.boxFilter(
            gray.astype(np.float32), -1, (patch, patch), normalize=True,
            borderType=cv2.BORDER_REPLICATE,
        )
        margin = max(patch // 2 + 1, int(round(shortest * 0.055)))
        search = np.zeros((h, w), dtype=np.uint8)
        if w > 2 * margin and h > 2 * margin:
            search[margin:h-margin, margin:w-margin] = 255
        else:
            search[:, :] = 255

        if last_center is not None:
            cx, cy = float(last_center[0]), float(last_center[1])
            radius = max(16, int(round(shortest * 0.38)))
            local = np.zeros_like(search)
            cv2.circle(local, (int(round(cx)), int(round(cy))), radius, 255, -1)
            local = cv2.bitwise_and(local, search)
            if cv2.countNonZero(local) >= max(16, patch * patch):
                search = local

        masked = mean_map.copy()
        masked[search == 0] = np.inf
        if not np.isfinite(masked).any():
            return (w // 2, h // 2), float(np.median(gray))
        flat = int(np.argmin(masked))
        cy, cx = np.unravel_index(flat, masked.shape)
        return (int(cx), int(cy)), float(mean_map[cy, cx])

    @staticmethod
    def _remove_border_components(mask: np.ndarray):
        h, w = mask.shape[:2]
        margin = max(4, min(10, int(round(min(w, h) * 0.05))))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        cleaned = np.zeros_like(mask)
        rejected = 0
        for i in range(1, count):
            bx = int(stats[i, cv2.CC_STAT_LEFT])
            by = int(stats[i, cv2.CC_STAT_TOP])
            bw = int(stats[i, cv2.CC_STAT_WIDTH])
            bh = int(stats[i, cv2.CC_STAT_HEIGHT])
            if (
                bx <= margin or by <= margin or
                bx + bw >= w - margin or by + bh >= h - margin
            ):
                rejected += 1
                continue
            cleaned[labels == i] = 255
        return cleaned, rejected, margin

    @staticmethod
    def _ellipse_metrics(mask: np.ndarray, contour: np.ndarray, ellipse: Ellipse):
        h, w = mask.shape[:2]
        (_, _), (ea, eb), _ = ellipse
        major = max(float(ea), float(eb), 1.0)
        minor = max(1.0, min(float(ea), float(eb)))
        aspect = _clamp01(minor / major)

        ellipse_fill = np.zeros((h, w), dtype=np.uint8)
        cv2.ellipse(ellipse_fill, ellipse, 255, -1)
        ellipse_area = cv2.countNonZero(ellipse_fill)
        fill = (
            cv2.countNonZero(cv2.bitwise_and(mask, ellipse_fill)) / float(ellipse_area)
            if ellipse_area else 0.0
        )

        contour_mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(contour_mask, [contour], -1, 255, 1)
        edge = np.zeros((h, w), dtype=np.uint8)
        thickness = max(2, int(round(min(w, h) * 0.025)))
        cv2.ellipse(edge, ellipse, 255, thickness)
        border = cv2.countNonZero(contour_mask)
        match = (
            cv2.countNonZero(cv2.bitwise_and(contour_mask, edge)) / float(border)
            if border else 0.0
        )
        return _clamp01(fill), _clamp01(match), aspect

    @staticmethod
    def _classic_score(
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

    @staticmethod
    def _thresholds(manual: int, dark_mean: float, previous: Optional[int]):
        manual = int(np.clip(manual, 5, 150))
        base = int(round(dark_mean))
        values = {
            manual,
            int(np.clip(manual - 10, 5, 150)),
            int(np.clip(manual + 10, 5, 150)),
            int(np.clip(base + 5, 5, 150)),
            int(np.clip(base + 15, 5, 150)),
            int(np.clip(base + 25, 5, 150)),
        }
        if previous is not None:
            values.add(int(np.clip(previous, 5, 150)))
        return sorted(values)

    def detect(
        self,
        roi_image: np.ndarray,
        *,
        manual_threshold: int = 75,
        last_center: Optional[Tuple[float, float]] = None,
        recent_area: Optional[float] = None,
        locked_frames: int = 0,
        previous_threshold: Optional[int] = None,
    ) -> HybridPupilResult:
        if roi_image is None or roi_image.size == 0:
            return HybridPupilResult(found=False, reason="empty_roi")
        gray = self._gray(roi_image)
        h, w = gray.shape[:2]
        if h < 12 or w < 12:
            return HybridPupilResult(found=False, reason="small_roi")

        manual = int(np.clip(int(manual_threshold), 5, 150))
        dark_point, dark_mean = self._darkest_patch(gray, last_center=last_center)
        thresholds = self._thresholds(manual, dark_mean, previous_threshold)
        anatomical = self._anatomical_mask(w, h)
        close_size = 5 if min(w, h) >= 70 else 3
        close_kernel = np.ones((close_size, close_size), np.uint8)
        open_kernel = np.ones((3, 3), np.uint8)
        roi_area = float(max(1, w * h))
        roi_median = float(np.median(gray))

        raw_candidates: List[HybridCandidate] = []
        masks = {}
        border_rejected_total = 0

        for threshold in thresholds:
            _, mask = cv2.threshold(gray, int(threshold), 255, cv2.THRESH_BINARY_INV)
            mask = cv2.bitwise_and(mask, anatomical)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_kernel)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_kernel)
            mask, rejected, _ = self._remove_border_components(mask)
            border_rejected_total += int(rejected)
            masks[int(threshold)] = mask

            count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, 8)
            for i in range(1, count):
                area = float(stats[i, cv2.CC_STAT_AREA])
                bx = int(stats[i, cv2.CC_STAT_LEFT]); by = int(stats[i, cv2.CC_STAT_TOP])
                bw = int(stats[i, cv2.CC_STAT_WIDTH]); bh = int(stats[i, cv2.CC_STAT_HEIGHT])
                if area < 8 or bw <= 0 or bh <= 0:
                    continue

                component = np.zeros_like(mask)
                component[labels == i] = 255
                contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                if not contours:
                    continue
                contour = max(contours, key=cv2.contourArea)
                perimeter = float(cv2.arcLength(contour, True))
                circularity = 4.0 * math.pi * area / max(1.0, perimeter * perimeter)
                hull = cv2.convexHull(contour)
                hull_area = float(cv2.contourArea(hull))
                solidity = area / max(1.0, hull_area)
                pixels = gray[labels == i]
                mean_intensity = float(np.mean(pixels)) if pixels.size else 255.0
                darkness_score = float(np.clip((roi_median - mean_intensity) / 90.0, 0.0, 1.0))

                ellipse = None
                if len(contour) >= 5:
                    try:
                        ellipse = cv2.fitEllipse(contour)
                        center = (float(ellipse[0][0]), float(ellipse[0][1]))
                    except cv2.error:
                        center = (float(centroids[i][0]), float(centroids[i][1]))
                else:
                    center = (float(centroids[i][0]), float(centroids[i][1]))

                classic_score = self._classic_score(
                    area=area, bw=bw, bh=bh, bx=bx, by=by, center=center,
                    roi_w=w, roi_h=h, circularity=circularity, solidity=solidity,
                    darkness_score=darkness_score, last_center=last_center,
                    recent_area=recent_area, locked_frames=locked_frames,
                )
                if classic_score <= 0.0:
                    continue

                contour_match = fill_ratio = ellipse_aspect = 0.0
                if ellipse is not None:
                    fill_ratio, contour_match, ellipse_aspect = self._ellipse_metrics(mask, contour, ellipse)
                jeo_score = _clamp01(
                    contour_match * 0.44 + fill_ratio * 0.30 +
                    ellipse_aspect * 0.18 + darkness_score * 0.08
                )

                # Manual threshold stays the reference. Automatic JEO hypotheses
                # can win only when their geometry/temporal evidence is better.
                manual_distance = abs(float(threshold) - float(manual))
                manual_score = math.exp(-manual_distance / 28.0)
                score = _clamp01(
                    classic_score * 0.64 + jeo_score * 0.28 + manual_score * 0.08
                )

                raw_candidates.append(HybridCandidate(
                    threshold=int(threshold), score=score,
                    classic_score=classic_score, jeo_score=jeo_score,
                    manual_score=float(manual_score), area=area,
                    area_ratio=area / roi_area, bbox=(bx, by, bw, bh),
                    center=center, contour=contour, ellipse=ellipse,
                    circularity=float(circularity), solidity=float(solidity),
                    darkness_score=darkness_score, contour_match=contour_match,
                    fill_ratio=fill_ratio, ellipse_aspect=ellipse_aspect,
                    mean_intensity=mean_intensity,
                ))

        if not raw_candidates:
            debug = masks.get(manual)
            result = HybridPupilResult(
                found=False, mask=debug, darkest_point=dark_point,
                threshold_value=manual, manual_threshold=manual,
                candidate_count=0, border_rejected=border_rejected_total,
                reason="no_classic_candidate", tested_thresholds=thresholds,
            )
            self.last_result = result
            return result

        # Merge the same physical pupil found at several thresholds. Consistent
        # support is a useful JEO-style signal and prevents same-center variants
        # from becoming a fake runner-up.
        raw_candidates.sort(key=lambda c: c.score, reverse=True)
        clusters = []
        cluster_radius = max(4.0, min(w, h) * 0.055)
        for candidate in raw_candidates:
            target = None
            for cluster in clusters:
                bx, by = cluster["best"].center
                if math.hypot(candidate.center[0] - bx, candidate.center[1] - by) <= cluster_radius:
                    target = cluster
                    break
            if target is None:
                clusters.append({"best": candidate, "items": [candidate]})
            else:
                target["items"].append(candidate)
                if candidate.score > target["best"].score:
                    target["best"] = candidate

        # During first acquisition the user's manual threshold is the anchor.
        # If it already produces a credible component, automatic JEO thresholds
        # are allowed to refine that same neighborhood but not jump to an
        # unrelated darker eyebrow/headset patch. Once locked, temporal
        # continuity becomes the stronger anchor.
        manual_candidates = [c for c in raw_candidates if c.threshold == manual]
        manual_best = max(manual_candidates, key=lambda c: c.score) if manual_candidates else None

        ranked = []
        for cluster in clusters:
            best = cluster["best"]
            support = len({c.threshold for c in cluster["items"]})
            best.support = support
            cluster_score = _clamp01(best.score + min(0.08, 0.018 * max(0, support - 1)))
            if last_center is None and manual_best is not None and manual_best.classic_score >= 0.36:
                dist_manual = math.hypot(
                    best.center[0] - manual_best.center[0],
                    best.center[1] - manual_best.center[1],
                )
                sigma = max(9.0, min(w, h) * 0.16)
                agreement = math.exp(-0.5 * (dist_manual / sigma) ** 2)
                cluster_score *= 0.58 + 0.42 * agreement
                if dist_manual <= cluster_radius * 1.6:
                    cluster_score = min(1.0, cluster_score + 0.025)
                if best.threshold == manual:
                    cluster_score = min(1.0, cluster_score + 0.020)
            ranked.append((cluster_score, best))
        ranked.sort(key=lambda item: item[0], reverse=True)

        best_score, best = ranked[0]
        runner = float(ranked[1][0]) if len(ranked) > 1 else 0.0
        margin = best_score - runner
        bootstrapping = last_center is None or locked_frames < 3
        if bootstrapping:
            found = bool(
                best_score >= 0.24 and best.darkness_score >= 0.06 and
                (len(ranked) == 1 or margin >= 0.010 or best_score >= 0.36)
            )
            reason = "bootstrap" if found else "bootstrap_rejected"
        else:
            found = bool(
                best_score >= 0.31 and
                (len(ranked) == 1 or margin >= 0.018 or best_score >= 0.56)
            )
            reason = "locked" if found else "locked_rejected"

        # Hysteresis: if the previous effective threshold sees the same pupil and
        # scores essentially the same, keep it to avoid threshold chatter.
        if found and previous_threshold is not None and best.threshold != int(previous_threshold):
            same_cluster = [
                c for c in raw_candidates
                if c.threshold == int(previous_threshold)
                and math.hypot(c.center[0] - best.center[0], c.center[1] - best.center[1]) <= cluster_radius
            ]
            if same_cluster:
                prev = max(same_cluster, key=lambda c: c.score)
                if prev.score >= best.score - 0.028:
                    best = prev
                    best.support = max(best.support, 1)
                    reason += "+hysteresis"

        mask = masks.get(best.threshold)
        result = HybridPupilResult(
            found=found,
            center=best.center if found else None,
            ellipse=best.ellipse if found else best.ellipse,
            contour=best.contour if found else best.contour,
            mask=mask,
            darkest_point=dark_point,
            threshold_value=int(best.threshold),
            manual_threshold=manual,
            confidence=float(best_score),
            classic_score=float(best.classic_score),
            jeo_score=float(best.jeo_score),
            area=float(best.area),
            area_ratio=float(best.area_ratio),
            circularity=float(best.circularity),
            solidity=float(best.solidity),
            aspect=float(best.ellipse_aspect),
            fill_ratio=float(best.fill_ratio),
            contour_match=float(best.contour_match),
            support=int(best.support),
            candidate_count=len(ranked),
            runner_up_score=runner,
            border_rejected=border_rejected_total,
            reason=reason,
            tested_thresholds=thresholds,
        )
        self.last_result = result
        return result
