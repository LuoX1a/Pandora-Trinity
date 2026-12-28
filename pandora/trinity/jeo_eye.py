"""Current-frame pupil geometry in the oriented source image, independent of semantic labels."""
import math
import time
from collections import deque

import cv2
import numpy as np
from pandora.tracking.jeo_pupil_backend import JeoPupilDetector
from . import GAZE_CONTRACT
from .ritnet_qt_worker import LatestEyeWorker


def measure(detector, frame, observed, frame_id, generation):
    start = time.perf_counter()
    result = detector.detect(frame)
    h,w = frame.shape[:2]
    row = dict(contract=GAZE_CONTRACT, frame_id=frame_id, source_generation=generation,
               t=observed, size=(w,h), valid=False, center=None, axes=None, angle_deg=None,
               quality=result.confidence, fill=result.fill_ratio, contour_match=result.contour_match,
               contour_area=result.area, reason="no_candidate")
    if result.found:
        (cx,cy),(a,b),angle = result.ellipse
        # fitEllipse axes are diameters. Export major-axis direction modulo 180 degrees.
        major,minor=max(a,b),min(a,b)
        theta=(angle if a>=b else angle+90.)%180.
        row["reason"]="ellipse_geometry"
        if (all(math.isfinite(v) for v in (cx,cy,major,minor,theta)) and 0<cx<w and 0<cy<h
                and 3<=minor<=major<min(w,h)*.75 and result.fill_ratio>=.65 and result.contour_match>=.55):
            # A filled ellipse alone can also be a uniform dark field or a border.
            # Compare the fitted region to a surrounding ring in original image pixels.
            ph = np.arange(48) * (2 * np.pi / 48)
            ca,sa = math.cos(math.radians(theta)),math.sin(math.radians(theta))
            u,v = .5*major*np.cos(ph),.5*minor*np.sin(ph)
            dx,dy = ca*u-sa*v,sa*u+ca*v
            def ring(scale):
                xs = np.rint(cx+scale*dx).astype(int)
                ys = np.rint(cy+scale*dy).astype(int)
                if xs.min()<0 or ys.min()<0 or xs.max()>=w or ys.max()>=h:
                    return None
                pixels=frame[ys,xs]
                if pixels.ndim==2:
                    pixels=cv2.cvtColor(pixels.reshape(-1,1,pixels.shape[-1]),cv2.COLOR_BGR2GRAY)
                return pixels.astype(np.float32).ravel()
            inner,outer=ring(.65),ring(1.38)
            row["reason"]="incomplete_boundary"
            if inner is not None and outer is not None:
                core,rim=float(np.median(inner)),float(np.median(outer))
                contrast=rim-core
                relative=contrast/max(1.,rim+core)
                support=int(np.count_nonzero(np.median((outer-inner).reshape(8,6),axis=1)>max(5.,.20*contrast)))
                row.update(contrast=contrast,relative_contrast=relative,
                           supported_sectors=support,reason="ambiguous_dark_edge")
                # A lash or lid crease can fit a long, dark ellipse. Require a
                # measurable closed boundary and support around the pupil.
                # For a weaker photometric edge require a better filled contour.
                evidence=(minor/major>=.30 and support>=6 and contrast>=8 and
                          (relative>=.60 or result.fill_ratio>=.93))
                if evidence:
                    row.update(valid=True,center=(cx,cy),axes=(major,minor),angle_deg=theta,reason="ok")
    end=time.perf_counter()
    row.update(completed=end, latency_ms=(end-start)*1000)
    return row


class JeoEyeWorker(LatestEyeWorker):
    def __init__(self,parent=None):
        super().__init__(parent)
        self._history=deque(maxlen=12)  # Only geometry, for exact-frame overlay lookup.
        self._display_frame=None

    def snapshot(self, generation, frame_id=None):
        with self._condition:
            if frame_id is None:
                row=self._history[-1] if self._history else None
                if row and row["source_generation"]==generation:return row,self._display_frame
            else:
                for row in reversed(self._history):
                    if row["frame_id"]==frame_id and row["source_generation"]==generation:return row,None
        return None,None

    def run(self):
        detector=JeoPupilDetector()
        completed=deque(maxlen=120)
        previous_gen=None
        inference_id=0
        while True:
            with self._condition:
                self._condition.wait_for(lambda:not self._running or self._latest is not None)
                if not self._running:break
                frame,stamp,fid,generation=self._latest
                self._latest=None
                replaced=self.replaced
            if generation!=previous_gen:
                completed.clear()
                previous_gen=generation
            try:
                row=measure(detector,frame,stamp,fid,generation)
            except (ValueError,cv2.error,ArithmeticError) as exc:
                now=time.perf_counter()
                row=dict(contract=GAZE_CONTRACT,frame_id=fid,source_generation=generation,t=stamp,
                         size=(frame.shape[1],frame.shape[0]),completed=now,latency_ms=None,valid=False,
                         center=None,axes=None,angle_deg=None,quality=0.,reason=type(exc).__name__)
            completed.append(row["completed"])
            inference_id+=1
            while len(completed)>1 and completed[-1]-completed[0]>2:completed.popleft()
            row.update(fps=(len(completed)-1)/(completed[-1]-completed[0]) if len(completed)>1 else 0.,
                       inference_id=inference_id,replaced=replaced)
            with self._condition:
                self._history.append(row)
                self._display_frame=frame
        with self._condition:
            self._history.clear()
            self._display_frame=None


def gaze_row(pupil, generation, now):
    if not pupil or generation is None or pupil["contract"]!=GAZE_CONTRACT or pupil["source_generation"]!=generation:
        return None
    if not 0<=now-pupil["t"]<=.20:return None
    features=None
    if pupil["valid"]:
        cx,cy=pupil["center"]; major,minor=pupil["axes"];w,h=pupil["size"]
        angle=math.radians(2*pupil["angle_deg"])
        scale=math.hypot(w,h)
        eccentricity=1-minor/major
        features=[cx/w,cy/h,major/scale,minor/scale,eccentricity*math.cos(angle),eccentricity*math.sin(angle)]
    return dict(t=pupil["t"],id=pupil["frame_id"],q=pupil["quality"],valid=features is not None,
                features=features,kind="jeo",state="valid" if features else "lost",
                opening=None,center=None,width=None)


def draw_pupil(frame, pupil):
    if not pupil or not pupil["valid"]:return frame
    out=cv2.cvtColor(frame,cv2.COLOR_GRAY2BGR) if frame.ndim==2 else frame.copy()
    color=(36,205,255)
    cv2.ellipse(out,(pupil["center"],pupil["axes"],pupil["angle_deg"]),color,1,cv2.LINE_AA)
    cv2.drawMarker(out,tuple(round(v) for v in pupil["center"]),color,cv2.MARKER_CROSS,9,1)
    return out

