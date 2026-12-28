"""Short, world-anchored target sweep. No prompted head turns or implied IMU data."""
from collections import deque
import math
import numpy as np
from .head_range import TURNS, pose_at, pupil_noise, rotation, xyz
from .ocular_calibration import CAMERAS, MAX_SKEW, MIN_FRAMES
from .eye_dynamics import level

CONTRACT="openxr_follow_dot_v1"
# Preserve the Classic auto-ROI groups. These keys label probe buckets only.
POSITIONS={"FIX_POINT":(0.,0.),"TURN_RIGHT":(-.68,0.),"TURN_LEFT":(.68,0.),
           "TURN_DOWN":(0.,-.60),"TURN_UP":(0.,.60)}

def limits_for(eyes):
    limits={}
    for name, (direction,axis,sign) in TURNS.items():
        rows=[eyes[k][direction] for k in CAMERAS if direction in eyes[k]]
        # An unobserved edge gets a shorter training target, never a measurement.
        limits[direction]=min(abs(POSITIONS[name][axis]),.93*min(x["extent"] for x in rows)) if rows else .42
    return limits

def valid_dot_range(data):
    try:
        if data["contract"]!=CONTRACT or data["distance_m"]!=1.5:
            return False
        eyes=data["eyes"]
        axes=set()
        for name,(direction,axis,_) in TURNS.items():
            for k in CAMERAS:
                if direction not in eyes[k]:continue
                row=eyes[k][direction]
                if not (row["n"]>=MIN_FRAMES and row["center_n"]>=MIN_FRAMES and
                        .19<=row["extent"]<=1.2 and 2<=row["noise_px"]<row["shift_px"]<650):
                    return False
                axes.add(axis)
        return len(axes)==2 and limits_for(eyes)==data["limits"]
    except (KeyError,TypeError,ValueError):
        return False

class DotRange:
    def __init__(self):
        self.name="FIX_POINT"
        self.todo=deque(list(POSITIONS)[1:])
        self.instructions=set()
        self.revision=0
        self.records={}
        self.baseline={}
        self.results={k:{} for k in CAMERAS}
        self.last_result=self.report=None
        self.retries=0
        self.interrupt()

    def interrupt(self):
        self.elapsed=0.
        self.samples={k:[] for k in CAMERAS}
        self.seen={}

    def resume_missing(self):
        # A complete pass can still miss an axis. Keep the measured axis
        # and retry only the missing directions, starting from the same anchor.
        if self.report is not None:
            axes={axis for direction,axis,_ in TURNS.values()
                  if any(direction in self.results[k] for k in CAMERAS)}
            missing=[key for key in POSITIONS if key in TURNS and TURNS[key][1] not in axes]
            if missing:
                self.name=missing[0]
                self.todo=deque(missing[1:])
            self.report=None
        self.retries=0
        self.interrupt()

    def feed(self,f,poses,rows,lids,refs,mapping,direction,dt):
        self.elapsed+=dt
        stage=self.name
        if f.get("anchored"):
            x,y=POSITIONS[stage]
            ray=np.array([.45*x,-.32*y,1.])
            expected=xyz(f["frontOrigin"])+rotation(f["frontRotation"])@ray*(1.5/np.linalg.norm(ray))
            if np.linalg.norm(expected-xyz(f["target"]))>.006:
                self.last_result=dict(stage=stage,passed=False,criterion="wrong_world_target")
                return "suspend"
        for side,k in mapping.items():
            r,l=rows[k],lids[k]
            if not r or not l or not r["valid"] or r["q"]<.15 or self.seen.get(k)==r["id"]:continue
            if (r["id"]!=l["id"] or r.get("generation")!=l["generation"] or abs(r["t"]-l["t"])>MAX_SKEW
                    or level(l["area"],refs[k])<.35):continue
            pose=pose_at(poses,r["t"])
            if not pose:continue
            label=direction(pose,side)
            if label is None:continue
            self.seen[k]=r["id"]
            self.samples[k].append(dict(t=r["t"],id=r["id"],generation=l["generation"],
                label=label,px=[r["features"][0]*640,r["features"][1]*480],
                quality=r["q"],target=pose["target"],pose=pose["rotation"],origin=pose[side]))
        center=stage=="FIX_POINT"
        if self.elapsed<(1.45 if center else .8):return
        measured={}
        for k,group in self.samples.items():
            if len(group)<MIN_FRAMES:continue
            pos=np.median([v["px"] for v in group],axis=0)
            label=np.median([v["label"] for v in group],axis=0)
            if center:
                self.baseline[k]=(pos,label,pupil_noise(group),len(group))
                measured[k]=len(group)
            elif k in self.baseline:
                d,axis,sign=TURNS[stage]
                origin,base,noise,n=self.baseline[k]
                shift=float(np.linalg.norm(pos-origin))
                extent=float(sign*(label[axis]-base[axis]))
                if not (.19<=extent<=1.2 and noise<shift<650):continue
                self.results[k][d]=dict(shift_px=shift,noise_px=noise,extent=extent,n=len(group),center_n=n)
                measured[k]=len(group)
        if not measured and self.elapsed<2.:return
        self.last_result=dict(stage=stage,passed=bool(measured),measured=measured,
                              criterion="dot_range" if measured else "insufficient_dot_motion")
        if center and not measured:
            self.retries+=1
            self.interrupt()
            return "retry" if self.retries<=1 else "suspend"
        self.records[stage]=self.samples
        if self.todo:
            self.name=self.todo.popleft()
            self.interrupt()
            return "next"
        self.report=dict(contract=CONTRACT,distance_m=1.5,limits=limits_for(self.results),eyes=self.results)
        if not valid_dot_range(self.report):
            self.last_result.update(passed=False,criterion="unobserved_axis")
            return "suspend"
        return "done"
