"""Conservative geometric checks, not a trained eye-presence classifier."""
import cv2
import numpy as np


FRAGMENTATION_FLAGS = frozenset({'fragmented_pupil', 'fragmented_iris'})


def evaluate_eye_mask(mask):
    flags = []
    full_height, full_width = mask.shape
    full_size = mask.size
    iris = cv2.inRange(mask, 2, 3)
    x0, y0, w, h = cv2.boundingRect(iris)
    # Preserve all iris and pupil components. The extra pixel is necessary
    # for the dilation ring. Even origins preserve 2x2 component scan order.
    left = max(0, x0-1) & ~1
    top = max(0, y0-1) & ~1
    region = np.s_[top:y0+h+1, left:x0+w+1]
    mask, iris = mask[region], iris[region]
    pupil = np.ascontiguousarray(mask == 3, dtype=np.uint8)
    total = cv2.countNonZero(pupil)
    count = 1
    if total:
        count, labels, stats, centers = cv2.connectedComponentsWithStats(pupil, connectivity=8)
    if total < max(4, full_size * 0.00005):
        return {'valid': False, 'quality_score': 0.0, 'quality_flags': ['pupil_missing'],
                'pupil_center_roi': None, 'pupil_candidate_roi': None,
                'pupil_component_count': count - 1, 'pupil_dominance': 0.0,
                'iris_component_count': None, 'iris_dominance': None}
    index = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    x, y, width, height, area = map(int, stats[index])
    # Recover integer coordinate sums before translating, avoiding an extra
    # rounding of the original full-frame centroid.
    cx = (round(float(centers[index,0])*area) + left*area) / area
    cy = (round(float(centers[index,1])*area) + top*area) / area
    component = np.ascontiguousarray(labels == index, dtype=np.uint8)
    pupil_dominance = area / total
    if pupil_dominance < 0.8:
        flags.append('fragmented_pupil')
    fraction = area / full_size
    if fraction > 0.30:
        flags.append('pupil_too_large')
    if min(width, height) / max(width, height) < 0.18:
        flags.append('pupil_shape')
    if x+left <= 0 or y+top <= 0 or x+left+width >= full_width or y+top+height >= full_height:
        flags.append('pupil_clipped')
    contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contour = max(contours, key=cv2.contourArea)
    perimeter = cv2.arcLength(contour, True)
    circularity = 4 * np.pi * cv2.contourArea(contour) / max(1, perimeter * perimeter)
    if circularity < 0.12:
        flags.append('pupil_irregular')
    count_i, labels_i, stats_i, _ = cv2.connectedComponentsWithStats(iris, 8)
    iris_index = int(labels_i[round(cy)-top, round(cx)-left])
    # A crescent or concave component can have its centroid outside itself.
    if iris_index == 0:
        overlaps = np.bincount(labels_i[component != 0], minlength=count_i)
        iris_index = int(np.argmax(overlaps[1:]) + 1) if count_i > 1 else 0
    iris_area = int(stats_i[iris_index, cv2.CC_STAT_AREA]) if iris_index else 0
    ratio = iris_area / max(1, area)
    if not 1.2 <= ratio <= 60:
        flags.append('iris_pupil_ratio')
    iris_dominance = iris_area / max(1, cv2.countNonZero(iris))
    if iris_dominance < 0.80:
        flags.append('fragmented_iris')
    ring = cv2.dilate(component, np.ones((3, 3), np.uint8)) - component
    coverage = float(np.count_nonzero((ring != 0) & (mask == 2))) / max(1, int(ring.sum()))
    if coverage < 0.55:
        flags.append('pupil_not_surrounded_by_iris')
    valid = not flags
    # A bounded engineering quality score, never a probability of a real eye.
    plausible = not set(flags).difference(FRAGMENTATION_FLAGS)
    score = float(min(1.0, circularity / 0.7, coverage)) if plausible else 0.0
    if plausible and not valid:
        score *= min(pupil_dominance, iris_dominance)
    return {'valid': valid, 'quality_score': score, 'quality_flags': flags,
            'pupil_center_roi': (cx, cy) if valid else None,
            'pupil_candidate_roi': (cx, cy) if plausible else None,
            'pupil_component_count': count - 1, 'pupil_dominance': pupil_dominance,
            'iris_component_count': count_i - 1, 'iris_dominance': iris_dominance,
            'pupil_circularity': float(circularity), 'iris_ring_coverage': coverage,
            'confidence_kind': 'geometric_quality_not_probability'}
