"""Spatial observations on the RAW labels, in the oriented full-camera frame."""
import math

import cv2
import numpy as np


def raw_eye_features(raw, evidence):
    h, w = raw.shape
    binary = cv2.compare(raw, 0, cv2.CMP_GT)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    pupil = evidence.get("pupil_candidate_frame")
    if pupil is not None:
        contours = [c for c in contours if cv2.pointPolygonTest(c, pupil, False) >= 0]
        if not contours:
            return None
    outline = max(contours, key=cv2.contourArea)
    x, y, width, height = cv2.boundingRect(outline)
    if width < 6 or height < 2 or cv2.contourArea(outline) < 8:
        return None
    # Use the connected eye surface around the candidate. Other islands, e.g.
    # a reflection on skin, must not inflate the apparent eyelid opening.
    support = np.zeros((height, width), np.uint8)
    cv2.drawContours(support, [outline], 0, 255, -1, offset=(-x, -y))
    local = cv2.bitwise_and(raw[y:y+height, x:x+width], raw[y:y+height, x:x+width], mask=support)
    hist = cv2.calcHist([local], [0], None, [4], [0, 4]).ravel()
    visible = float(sum(hist[1:]))
    if not visible:
        return None
    fractions = [float(n / visible) for n in hist[1:]]
    iris = cv2.compare(local, 1, cv2.CMP_GT)
    parts, _ = cv2.findContours(iris, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if pupil and parts:
        parts = [c for c in parts if cv2.pointPolygonTest(c, (pupil[0]-x, pupil[1]-y), False) >= 0]
    result = dict(surface_center=((x+width/2)/w, (y+height/2)/h),
                  width=width/w, opening=visible/(width*h), fractions=fractions,
                  clipped=x == 0 or y == 0 or x+width == w or y+height == h,
                  iris_center=None, iris_edge=None, gaze_features=None)
    if not parts:
        return result
    edge = max(parts, key=cv2.contourArea)
    moment = cv2.moments(edge)
    if moment["m00"] < 5:
        return result
    ix = x + moment["m10"]/moment["m00"]
    iy = y + moment["m01"]/moment["m00"]
    result["iris_center"] = [ix/w, iy/h]
    if len(edge) >= 5:
        (ex, ey), axes, angle = cv2.fitEllipse(edge)
        result["iris_edge"] = [ex+x, ey+y, *axes, angle]
    if pupil is None or result["clipped"] or not fractions[1]:
        return result
    px, py = pupil
    upper = min(height, max(0, round(iy-y)))
    symmetry = cv2.countNonZero(local[:upper])/visible if upper else 0.
    tilt = math.atan2(2*moment["mu11"], moment["mu20"]-moment["mu02"])/2
    result["gaze_features"] = [px/w, py/h, ix/w, iy/h, (px-ix)/w, (py-iy)/h,
        math.sqrt(moment["m00"]/(w*h)), fractions[2]/max(.001, fractions[1]+fractions[2]),
        fractions[0], symmetry, math.sin(2*tilt), evidence.get("pupil_circularity", 0.)]
    return result
