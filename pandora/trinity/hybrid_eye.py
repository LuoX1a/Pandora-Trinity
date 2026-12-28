"""Two independent observations. Each timestamp belongs to its own source frame."""
from collections import deque

from .jeo_eye import gaze_row
from .eye_dynamics import surface
from .ocular_calibration import compact
from .vr_preflight import EyeGate


def segmentation_support(pupil, sample):
    """RITNet can veto background. Only JEO provides the pupil geometry."""
    if not pupil or not pupil.get("valid"):
        return pupil
    s=sample or {}
    raw=s.get("segmentation_raw",s.get("raw_mask"))
    counts=s.get("raw_class_areas_px",s.get("raw_class_areas"))
    reason=None
    if (pupil["source_generation"]!=s.get("source_generation") or pupil["frame_id"]!=s.get("frame_id")
            or pupil["t"]!=s.get("observed_monotonic")):
        reason="unpaired_frame"
    elif raw is None or getattr(raw,"ndim",0)!=2 or tuple(raw.shape[::-1])!=tuple(pupil["size"]):
        reason="missing_segmentation"
    elif not counts or len(counts)!=4 or sum(counts)!=raw.size or not sum(counts[1:]):
        reason="empty_segmentation"
    else:
        x,y=map(round,pupil["center"])
        # Five constant-cost samples inside the fitted ellipse tolerate a hole
        # at its exact centre. No recrop, mask edits or search for a new centre.
        d=max(1,round(min(pupil["axes"])*.20))
        h,w=raw.shape
        if not any(0<=u<w and 0<=v<h and 1<=raw[v,u]<=3
                   for u,v in ((x,y),(x-d,y),(x+d,y),(x,y-d),(x,y+d))):
            reason="ellipse_on_background"
    if reason:
        return dict(pupil,valid=False,center=None,axes=None,angle_deg=None,quality=0.,reason=reason)
    return pupil


class HybridEyeGate:
    def __init__(self):
        self.lids=EyeGate()
        self.pupils=deque(maxlen=96)
        self.generation=None
        self.surface=None
        self.last_id=self.last_t=-1

    def observe(self,sample,now,baseline,*,areas=False):
        s=sample or {}
        report,lid_sample,lid_transport=self.lids.observe(s,now,None if areas else baseline)
        lid=compact(lid_sample)
        if lid:
            # Keep Fix 13's anatomical checks and opening. Never expose semantic
            # pupil/iris features to a gaze fit, even when JEO has no result.
            lid.update(features=None,lid_supported=lid["valid"],kind="ritnet_lid")
        gen=s.get("capture_generation",s.get("source_generation"))
        if self.generation!=gen:
            self.generation=gen
            self.pupils.clear()
            self.last_id=self.last_t=-1
        eye=segmentation_support(s.get("jeo"),s)
        if eye and eye["valid"] and not lid_transport:
            eye=dict(eye,valid=False,center=None,axes=None,angle_deg=None,quality=0.,reason="invalid_segmentation_transport")
        gaze=gaze_row(eye,gen,now)
        angle=s.get("rotation_clockwise")
        oriented=bool(eye and angle in (0,90,180,270) and
                      tuple(eye["size"])==((480,640) if angle in (90,270) else (640,480)))
        if gaze and (not oriented or not report["camera"] or s.get("stream_connected") is False or
                     gaze["id"]<self.last_id or gaze["t"]<self.last_t or
                     (gaze["id"]==self.last_id and gaze["t"]!=self.last_t)):
            gaze=None
        if gaze and gaze["id"]!=self.last_id:
            self.pupils.append((gaze["t"],gaze["valid"]))
            self.last_id,self.last_t=gaze["id"],gaze["t"]
        while self.pupils and now-self.pupils[0][0]>1.5:self.pupils.popleft()
        positives=[t for t,valid in self.pupils if valid]
        stable=bool(len(positives)>=max(6,.35*len(self.pupils)) and now-positives[-1]<=.45)
        # Carry the observed frame's identity for diagnostics, but never expose
        # an expired or differently oriented ellipse as current VR geometry.
        delivered=eye
        if eye and gaze is None:
            delivered=dict(eye,valid=False,center=None,axes=None,angle_deg=None,reason="stale_or_wrong_source")
        report.update(jeo=delivered, gaze=bool(gaze and gaze["valid"]),lid_reason=report["reason"],
                      stable=stable and lid_transport)
        if report["camera"] and s.get("stream_connected") is not False and not stable:report["reason"]=("JEO: "+eye["reason"] if gaze and not gaze["valid"]
                                        else "esperando pupila JEO estable")
        elif stable and lid_transport:report["reason"]="aceptada"
        report["gaze_reason"]=("aceptada" if gaze and gaze["valid"] else
                               eye["reason"] if gaze else "sin medición JEO reciente de esta cámara")
        if stable and not lid_transport:report["reason"]=report["lid_reason"]
        if eye and not eye["valid"]:
            report["reason"]=report["gaze_reason"]
        if areas:
            lid=surface(s,self.surface) if lid_transport else None
            if lid:
                self.surface=lid
            report.update(surface=lid,area_transport=bool(lid))
        return report,gaze,lid,lid_transport or gaze is not None

