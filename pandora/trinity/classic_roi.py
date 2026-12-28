"""Trinity Classic. Compute pupil geometry only on a view of the oriented camera frame."""
import math
import cv2
import numpy as np
from pandora.tracking.classic_candidate import classic_score
from .semantic_pupil import SemanticGate
from .eye_dynamics import level

DEFAULT_THRESHOLD=20
MIN_SIDE=24


def settings(roi=None,threshold=DEFAULT_THRESHOLD):
    """Immutable settings snapshot for the per-camera worker and profile key."""
    if not isinstance(threshold,int) or not 5<=threshold<=150:
        threshold=DEFAULT_THRESHOLD
    if (not isinstance(roi,(tuple,list)) or len(roi)!=4 or
        not all(type(v) is int and 0<=v<=640 for v in roi) or min(roi[2:])<MIN_SIDE):
        roi=None
    return (tuple(roi) if roi else None,threshold)


def fits(config,size):
    roi,_=config
    return bool(roi and roi[0]+roi[2]<=size[0] and roi[1]+roi[3]<=size[1])


def detect(frame,config,frame_id,generation,stamp):
    """Classic manual intensity + Classic shape scoring. No alternate threshold or neural centre."""
    h,w=frame.shape[:2]
    roi,threshold=config
    result=dict(valid=False,reason="classic_roi_required",config=config,frame_id=frame_id,
                generation=generation,t=stamp,size=(w,h))
    if not fits(config,(w,h)):return result
    x,y,rw,rh=roi
    patch=frame[y:y+rh,x:x+rw]
    gray=cv2.cvtColor(patch,cv2.COLOR_BGR2GRAY) if frame.ndim==3 else patch
    _,mask=cv2.threshold(gray,threshold,255,cv2.THRESH_BINARY_INV)
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    best=None
    second=0.
    mean=cv2.mean(gray)[0]
    for c in contours:
        bx,by,bw,bh=cv2.boundingRect(c)
        if min(bw,bh)<3 or bw*bh<.0007*rw*rh:continue
        area=cv2.contourArea(c)
        if area<8:continue
        perimeter=cv2.arcLength(c,True)
        if perimeter<=0:continue
        local=np.zeros((bh,bw),np.uint8)
        cv2.drawContours(local,[c],0,255,-1,offset=(-bx,-by))
        cv2.bitwise_and(local,mask[by:by+bh,bx:bx+bw],dst=local)
        m=cv2.moments(local,True)
        count=int(m["m00"])
        if count<9:continue
        cx,cy=bx+m["m10"]/count,by+m["m01"]/count
        solidity=min(1.,area/max(1.,cv2.contourArea(cv2.convexHull(c))))
        contrast=mean-cv2.mean(gray[by:by+bh,bx:bx+bw],mask=local)[0]
        if contrast<=0:continue
        q=classic_score(area=count,bw=bw,bh=bh,bx=bx,by=by,
            center=(cx,cy),roi_w=rw,roi_h=rh,circularity=4*math.pi*area/perimeter**2,
            solidity=solidity,darkness_score=contrast/90.)
        if q<=0:continue
        # Only the extent of this current component sets the measured centre.
        # Internal highlights change its mass more than its outside bounds.
        candidate=dict(q=q,center=(x+bx+(bw-1)*.5,y+by+(bh-1)*.5),
                       centroid=(cx+x,cy+y),area=count,width=bw,height=bh,
                       fill=count/(bw*bh),solidity=solidity,box=(x+bx,y+by,bw,bh))
        if best is None or q>best["q"]:
            if best:second=best["q"]
            best=candidate
        else:second=max(second,q)
    if not best or best["q"]<.45:
        return dict(result,reason="classic_no_blob")
    if second and best["q"]-second<.018:
        return dict(result,reason="classic_ambiguous")
    return dict(result,**best,valid=True,reason="ok")


HOLD_SECONDS = .20
HOLD_FRAMES = 4


class ClassicHistory:
    """One camera only. Keep the last observation separate from the current reading."""

    def __init__(self):
        self.key = self.seen = self.last = self.pending = None
        self.locked = self.misses = 0

    def _clear_lock(self):
        self.last = self.pending = None
        self.locked = self.misses = 0

    def update(self, packet):
        key = packet["generation"], packet["config"], packet["size"]
        stamp, fid = packet["t"], packet["frame_id"]
        if stamp is None or not math.isfinite(stamp):
            self._clear_lock()
            return self._reject(packet, "classic_bad_time")
        if self.key != key:
            self._clear_lock()
            self.key, self.seen = key, None
        if self.seen and (stamp <= self.seen[0] or fid <= self.seen[1]):
            return self._reject(packet, "classic_out_of_order")
        self.seen = stamp, fid
        if self.last and stamp - self.last["t"] > HOLD_SECONDS:
            self._clear_lock()

        reason = packet["reason"]
        if packet["valid"] and self.last and self.locked >= 4:
            # A broad ROI can make a lash-to-pupil jump smaller than the legacy
            # 48% limit. Bound that radius by the size of the previous component.
            span = max(self.last["width"], self.last["height"])
            side = min(packet["config"][0][2:])
            limit = max(28., min(.48 * side, 1.5 * span))
            jump = math.dist(packet["center"], self.last["center"]) > limit
            if jump:
                confirmed = (self.pending and stamp - self.pending["t"] <= .10 and
                             math.dist(packet["center"], self.pending["center"]) <=
                             max(8., .5 * min(packet["width"], packet["height"])))
                if not confirmed:
                    reason = "classic_jump"
                else:
                    self.locked = 0
        if packet["valid"] and reason == "ok":
            self.last = packet
            self.pending = None
            self.locked += 1
            self.misses = 0
            return packet
        self.pending = packet if reason == "classic_jump" else None
        self.misses += 1
        result = self._reject(packet, reason)
        if self.last and self.misses <= HOLD_FRAMES:
            result["held"] = dict(center=self.last["center"], t=self.last["t"],
                                  frame_id=self.last["frame_id"])
        elif self.misses > HOLD_FRAMES:
            self._clear_lock()
        return result

    @staticmethod
    def _reject(packet, reason):
        return dict(valid=False, reason=reason, center=None, q=0.,
                    **{k: packet[k] for k in ("config", "frame_id", "generation", "t", "size")})


def reading(packet,area,config,size):
    row=dict(kind="classic_pupil",id=area["id"],t=area["t"],generation=area["generation"],
             q=0.,features=None,valid=False,state="classic_unpaired",center=None,opening=None,width=None)
    if (not packet or packet.get("config")!=config or packet.get("frame_id")!=area["id"]
            or packet.get("generation")!=area["generation"] or packet.get("t")!=area["t"]
            or packet.get("size")!=size):
        return row
    if not packet["valid"]:return dict(row,state=packet["reason"])
    if not fits(config,size):return row
    w,h=size
    cx,cy=packet["center"]
    x,y,rw,rh=config[0]
    if not (x<=cx<x+rw and y<=cy<y+rh and .15<=packet["q"]<=1.):return row
    f=[cx/w,cy/h,packet["width"]/w,packet["height"]/h,packet["fill"],packet["solidity"]]
    if not all(0<=v<=1 for v in f):return row
    return dict(row,valid=True,state="ok",features=f,q=packet["q"],frame_size_px=(w,h))


class ClassicGate(SemanticGate):
    """Reuse only the full RAW area/transport checks, including the blink recount."""
    candidate_name="classic_pupil"

    def measurement(self,s,area,baseline):
        packet=s.get("classic_pupil")
        row=reading(packet,area,s.get("classic_config"),tuple(s["frame_size_px"]))
        if row["valid"] and (not area["area"] or (baseline and "closed" in baseline
                and "natural" in baseline and level(area["area"],baseline)<.35)):
            row.update(valid=False,features=None,q=0.,state="aperture")
        return (packet if row["valid"] else None),row

