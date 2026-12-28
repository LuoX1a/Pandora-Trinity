"""RITNet RAW-only gaze candidates. No ellipse fit, preview or JEO input."""
import math
import cv2
import numpy as np

from .vr_preflight import EyeGate
from .eye_dynamics import surface
from .ritnet_inference import class_areas


def geometry(raw):
    if raw is None or raw.ndim!=2 or raw.dtype!=np.uint8:
        return None
    h,w=raw.shape
    mask=cv2.compare(raw,3,cv2.CMP_EQ)
    parts,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    if not parts:return None
    part=max(parts,key=cv2.contourArea)
    m=cv2.moments(part)
    area=m["m00"]
    if area<=0:return None
    x,y,bw,bh=cv2.boundingRect(part)
    # Count actual class-3 pixels; a hole or a second island is not a pupil.
    inside=np.zeros((bh,bw),dtype=np.uint8)
    cv2.drawContours(inside,[part],0,255,-1,offset=(-x,-y))
    local=cv2.bitwise_and(mask[y:y+bh,x:x+bw],inside)
    pix=cv2.moments(local,True)
    count=int(pix["m00"])
    if not count:return None
    center=[x+pix["m10"]/count,y+pix["m01"]/count]
    dominance=count/max(1,cv2.countNonZero(mask))
    solidity=min(1.,area/max(1.,cv2.contourArea(cv2.convexHull(part))))
    fill=count/(bw*bh)
    q=dominance*math.sqrt(solidity*fill)
    reason="ok"
    if min(bw,bh)<3 or count<9:reason="tiny_component"
    elif dominance<.55:reason="fragmented_pupil"
    elif min(x,y,w-x-bw,h-y-bh)==0:reason="truncated_by_camera"
    elif q<.15:reason="weak_component"
    return dict(center=center,size=[w,h],area=count,components=len(parts),dominance=dominance,
                width=bw,height=bh,solidity=solidity,fill=fill,shape_quality=q,reason=reason)


def observation(candidate,area,ref=None):
    quality=0.
    features=None
    reason="no_pupil"
    if candidate:
        c=candidate
        reason=c["reason"]
        quality=c["shape_quality"]
        natural=(ref or {}).get("natural",{}).get("pupil",0)
        closed=(ref or {}).get("closed",{}).get("pupil_hi",0)
        if reason=="ok" and closed and c["area"]<=closed:
            reason="closed_residue"
        if reason=="ok" and natural:
            quality*=math.sqrt(min(1.,c["area"]/natural,natural/c["area"]))
            if quality<.15:reason="low_relative_support"
        if reason=="ok":
            w,h=c["size"]
            x,y=c["center"]
            features=[x/w,y/h,c["width"]/w,c["height"]/h,c["fill"],c["solidity"]]
    return dict(kind="ritnet_pupil",t=area["t"],id=area["id"],q=quality if features else 0.,
                features=features,valid=bool(features),state=reason,opening=None,center=None,width=None)


class SemanticGate:
    candidate_name="semantic_pupil"

    def measurement(self,s,area,baseline):
        key=area["generation"],area["id"],area["t"]
        if key!=self.key:
            self.key=key
            self.cached=geometry(s["segmentation_raw"])
        return self.cached,observation(self.cached,area,baseline)

    def __init__(self):
        self.transport=EyeGate()
        self.area=None
        self.cached=None
        self.key=None
        self.recount_key=None
        self.recount=None

    def observe(self,sample,now,baseline,*,areas=True,verify_pixels=False):
        s=sample or {}
        report,_,ok=self.transport.observe(s,now,None)
        area=surface(s,self.area) if ok else None
        if area and verify_pixels:
            # During eyelid calibration trust only the full oriented RAW mask.
            # Recount once per camera frame, even when XR polls at 90 Hz.
            ident=(area["generation"],area["id"],area["t"])
            if self.recount_key!=ident:
                self.recount=class_areas(s["segmentation_raw"])
                self.recount_key=ident
            if self.recount!=tuple(s["raw_class_areas_px"]):
                report["reason"]="raw_pixel_count_mismatch"
                area=None
                ok=False
        gaze=None
        candidate=None
        if area:
            self.area=area
            candidate,gaze=self.measurement(s,area,baseline)
        reason=gaze["state"] if gaze else report["reason"]
        good=bool(gaze and gaze["valid"])
        report[self.candidate_name]=candidate
        report.update(lid_reason=report["reason"],gaze_reason=reason,reason=reason,
                      jeo=None,gaze=good,surface=area,
                      area_transport=bool(area),quality=gaze["q"] if gaze else 0.,
                      confidence=gaze["q"] if gaze else 0.,state=reason)
        return report,gaze,area,ok

