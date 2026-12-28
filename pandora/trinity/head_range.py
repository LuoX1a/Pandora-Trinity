"""Personal range from a world-fixed target and time-aligned OpenXR/pupil samples."""
from collections import deque
import math
from statistics import median

import numpy as np

from .ocular_calibration import CAMERAS, MIN_FRAMES, MAX_SKEW
from .eye_dynamics import level

# Requested head direction -> local gaze direction, feature axis and sign.
# Unity +Y is up; the tangent-space label has +Y down.
TURNS={"TURN_UP":("down",1,1),"TURN_DOWN":("up",1,-1),
       "TURN_LEFT":("right",0,1),"TURN_RIGHT":("left",0,-1)}
PAIR={"TURN_UP":"TURN_DOWN","TURN_DOWN":"TURN_UP",
      "TURN_LEFT":"TURN_RIGHT","TURN_RIGHT":"TURN_LEFT"}
CONTRACT="openxr_fixed_point_range_v1"


def xyz(v):
    return np.array([v[k] for k in "xyz"],dtype=float)


def target_offset(f):
    """Signed bearing and elevation of the headset relative to the world dot."""
    forward=rotation(f["rotation"])[:,2]
    ray=xyz(f["target"])-xyz(f["head"])
    def angles(a):
        return math.atan2(a[0],a[2]), math.atan2(a[1],math.hypot(a[0],a[2]))
    yaw,pitch=angles(forward)
    tx,ty=angles(ray)
    return math.degrees(math.remainder(yaw-tx,2*math.pi)),math.degrees(pitch-ty)


def rotation(q):
    x,y,z,w=(q[k] for k in "xyzw")
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],
                     [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],
                     [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])


def motion(frame):
    # Optional provider values only. Never label a pose derivative as raw IMU.
    return {key:frame[key] for key in ("headVelocity","headAngularVelocity","headAcceleration")
            if frame.get("has"+key[0].upper()+key[1:]) and key in frame
            and np.isfinite(xyz(frame[key])).all()}


def pupil_noise(samples):
    """Short-lag jitter in source pixels, without treating reading span as noise."""
    if len(samples)<MIN_FRAMES:return 2.
    px=np.asarray([s["px"] for s in samples],dtype=float)
    dt=np.diff([s["t"] for s in samples])
    contiguous=(dt>0)&(dt<=.08)
    # Difference of independent samples has twice the position variance.
    # Preserve the previous conservative spread when the track is sparse.
    if np.count_nonzero(contiguous)<MIN_FRAMES-1:
        return max(2.,2.*float(np.median(np.linalg.norm(px-np.median(px,axis=0),axis=1))))
    jumps=np.linalg.norm(np.diff(px,axis=0)[contiguous],axis=1)
    return max(2.,math.sqrt(2.)*float(np.median(jumps)))


def pose_motion(a,b):
    """Signed world-space motion from consecutive Unity XR poses, never raw IMU."""
    if a is None:
        return None
    dt=b["t"]-a["t"]
    if not 0.<dt<=.070:
        return None
    # Unit quaternion b * inverse(a), shortest arc across q / -q.
    p,q=a["rotation"],b["rotation"]
    u,v=xyz(p),xyz(q)
    scalar=p["w"]*q["w"]+float(u@v)
    vector=p["w"]*v-q["w"]*u+np.cross(u,v)
    if scalar<0:
        scalar,vector=-scalar,-vector
    sine=float(np.linalg.norm(vector))
    angular=vector*(2.*math.atan2(sine,scalar)/(max(sine,1e-12)*dt))
    linear=(xyz(b["head"])-xyz(a["head"]))/dt
    provided=motion(b)
    silent=[key for key,velocity,floor in (("headVelocity",linear,.02),("headAngularVelocity",angular,.10))
            if key in provided and not any(provided[key].values()) and np.linalg.norm(velocity)>floor]
    return dict(source="unity_xr_pose_delta",dt=dt,world_m_s=linear.tolist(),
                world_rad_s=angular.tolist(),zero_while_moving=silent)


def pose_at(poses,t):
    """Bracket the MJPEG receipt with two rendered, settled poses, never extrapolate."""
    after=None
    for before in reversed(poses):
        if before["t"]>t:
            after=before
            continue
        if before["t"]==t:
            return before
        if after is None or after["t"]-before["t"]>.070:
            return None
        a=(t-before["t"])/(after["t"]-before["t"])
        p=dict(before,t=t)
        for key in ("head","left","right","target","rotation"):
            axes="xyzw" if key=="rotation" else "xyz"
            v=np.array([before[key][i] for i in axes])
            w=np.array([after[key][i] for i in axes])
            if key=="rotation" and v@w<0:
                w=-w
            u=v+(w-v)*a
            if key=="rotation":
                u/=np.linalg.norm(u)
            p[key]=dict(zip(axes,u.tolist()))
        return p
    return None


def in_range(target,limits):
    if not limits:
        return target
    # Preserve point identities and depths. Map the nominal cardinal extrema
    # to the measured range and keep diagonals inside its inscribed ellipse.
    x,y=target
    sx=min(1.,limits["right" if x>=0 else "left"]/.78)
    sy=min(1.,limits["down" if y>=0 else "up"]/.73)
    radial=max(1.,math.hypot(x/.78,y/.73))
    return (x*sx/radial,y*sy/radial)


def valid_range(data):
    try:
        if data["contract"]!=CONTRACT or data["distance_m"]!=1.5:
            return False
        for direction,axis,_ in TURNS.values():
            evidence=[data["eyes"][k][direction] for k in CAMERAS if direction in data["eyes"][k]]
            if not evidence or not all(e["n"]>=MIN_FRAMES and 0<e["extent"]<2 and e["turn_deg"]>=4.
                       and e["shift_px"]>0 and e["progress_px"]>0 for e in evidence):
                return False
            v=min(.78 if axis==0 else .73,.9*min(e["extent"] for e in evidence))
            if not math.isclose(data["limits"][direction],v,abs_tol=1e-6):
                return False
        return True
    except (TypeError,KeyError,ValueError):
        return False


class HeadRange:
    def __init__(self):
        self.name="FIX_POINT"
        self.todo=list(TURNS)
        self.elapsed=0.
        self.neutral=None
        self.origin=None
        self.target=None
        self.baseline={}
        self.results={k:{} for k in CAMERAS}
        self.records={}
        self.samples={k:deque(maxlen=360) for k in CAMERAS}
        self.seen={}
        self.errors=0
        self.rejected={}
        self.peak=0.
        self.held=0.
        self.report=None
        self.last_result=None
        self.revision=0
        self.rest_pitch=0.
        self.instructions=set()
        self.opposite_peak=self.opposite_held=self.off_axis=0.

    def reset(self,name):
        self.name=name
        self.elapsed=self.held=self.peak=0.
        self.opposite_peak=self.opposite_held=self.off_axis=0.
        self.seen.clear()
        self.rejected={}
        for v in self.samples.values():
            v.clear()

    def interrupt(self):
        self.reset("RETURN_CENTER" if self.baseline else "FIX_POINT")

    def finish(self,ok,reason,observed=None):
        name=self.name
        actual=observed or name
        self.last_result=dict(stage=name,passed=ok,criterion=reason,
            counts={k:len(v) for k,v in self.samples.items()},rejected=dict(self.rejected),
            peak_deg=round(self.peak,2),opposite_peak_deg=round(self.opposite_peak,2),seconds=round(self.elapsed,3))
        if not ok:
            self.errors+=1
            if self.errors>=2:
                return "suspend"
            self.interrupt()
            return "retry"
        if name in TURNS:
            self.last_result["observed"]=actual
            self.last_result["instruction"]="TURN_OTHER" if name in self.instructions else name
            if name!=actual:self.instructions.add(name)
            self.last_result["measured"]={k:self.results[k].get(TURNS[actual][0]) for k in CAMERAS}
            self.todo.remove(actual)
            self.errors=0
            self.reset("RETURN_CENTER")
        elif self.todo:
            self.reset(self.todo[0])
        else:
            limits={d:min(.78 if ax==0 else .73,.90*min(self.results[k][d]["extent"] for k in CAMERAS if d in self.results[k]))
                    for d,ax,_ in TURNS.values()}
            self.report=dict(contract=CONTRACT,distance_m=1.5,limits=limits,eyes=self.results)
            return "done" if valid_range(self.report) else "suspend"
        return "next"

    def angles(self,f):
        forward=self.neutral.T@rotation(f["rotation"])[:,2]
        return (math.degrees(math.atan2(forward[0],forward[2])),
                math.degrees(math.atan2(forward[1],math.hypot(forward[0],forward[2]))))

    def measure(self,k,d,axis,sign,factor=1):
        base=self.baseline[k]
        qualified=[]
        for row in self.samples[k]:
            extent=sign*(row["label"][axis]-base["label"][axis])
            # Rotation and relative eye ray must agree. A sideways step
            # or a head turn without pupil response cannot establish an edge.
            if factor*row["turn"]>=4. and extent>.06:
                qualified.append((extent,row))
        if len(qualified)<MIN_FRAMES:
            return None
        qualified.sort(key=lambda v:v[0])
        edge=qualified[-max(MIN_FRAMES,len(qualified)//3):]
        positions=np.array([v["px"] for _,v in edge])
        center=np.median(positions,axis=0)
        # A frozen candidate displaced from the original neutral pupil is
        # still not compensatory motion. Check progress within this turn.
        angle=median(factor*v["turn"] for _,v in edge)
        near=[v["px"] for v in self.samples[k] if -.5<=factor*v["turn"]<=min(.72*angle,angle-2.)]
        if len(near)<3:
            return None
        start=np.median(near,axis=0)
        # Use only measured pupil positions. No central pupil observation is
        # necessary when two separated parts of this turn have coverage.
        shift=center-start
        length=float(np.linalg.norm(shift))
        if length<=base["noise"] or np.median(np.linalg.norm(positions-center,axis=1))>length*.65:
            return None
        unit=shift/length
        inner=np.array(near)
        progress=float(np.percentile((positions-start)@unit,25)-np.percentile((inner-start)@unit,75))
        if np.median(np.linalg.norm(inner-start,axis=1))>length*.75:
            return None
        if progress<max(1.25,.20*length):
            return None
        opposite={"up":"down","down":"up","left":"right","right":"left"}[d]
        if opposite in self.results[k]:
            other=self.results[k][opposite]["delta"]
            if np.dot(other,shift)>=0:
                return None
        cross=("down","up") if axis==0 else ("left","right")
        reference=self.results[k].get(cross[0]) or self.results[k].get(cross[1])
        if reference:
            perpendicular=reference["delta"]
            if abs(np.dot(perpendicular,shift))>.92*math.hypot(*perpendicular)*length:
                return None
        return dict(extent=median(x for x,_ in edge),n=len(qualified),delta=shift.tolist(),
                    shift_px=length,turn_deg=angle,progress_px=progress)

    def feed(self,f,poses,rows,lids,refs,mapping,direction,dt):
        self.elapsed+=dt
        if self.elapsed>14:
            return self.finish(False,"insufficient_personal_range")
        if self.neutral is None:
            self.neutral=rotation(f["frontRotation"]) if f.get("anchored") else np.eye(3)
            self.origin=xyz(f["frontOrigin"] if f.get("anchored") else f["head"])
            self.target=xyz(f["target"])
            if f.get("anchored") and (np.linalg.norm(self.target-self.origin-1.5*self.neutral[:,2])>.003
                                      or abs(self.neutral[1,2])>.002):
                return self.finish(False,"invalid_anchor")
        if np.linalg.norm(self.target-xyz(f["target"]))>.003:
            return self.finish(False,"world_anchor_changed")
        if np.linalg.norm(self.origin-xyz(f["head"]))>.30 or f["angular"]>85 or f["linear"]>.65:
            self.held=self.opposite_held=0.
            return
        move=self.name in TURNS
        angles=self.angles(f)
        if move:
            d,axis,sign=TURNS[self.name]
            turn=angles[axis]*(-sign if axis==0 else sign)
            if abs(angles[1-axis])>max(6.,abs(turn)*.65):
                self.held=self.opposite_held=0.
                self.off_axis+=dt
                if self.off_axis>=3.:return self.finish(False,"off_axis")
                return
            self.off_axis=0.
            self.peak=max(self.peak,turn)
            self.opposite_peak=max(self.opposite_peak,-turn)
            self.opposite_held=self.opposite_held+dt if turn<=-4 and f["angular"]<6 else 0.
            if turn>=4 and f["angular"]<6:
                self.held+=dt
            else:
                self.held=0.
        else:
            if self.name=="RETURN_CENTER":
                # Return to the visible world dot, not the incidental yaw
                # in the initial reading window. Keep the user's resting pitch.
                yaw,pitch=target_offset(f)
                angles=(yaw,pitch-self.rest_pitch)
            limit=12. if self.name=="FIX_POINT" else 6.
            if max(map(abs,angles))>limit or f["angular"]>25:
                self.held=0.
                return
            self.held+=dt
            turn=0.
        for side,k in mapping.items():
            r,l=rows[k],lids[k]
            if not r or self.seen.get(k)==r["id"]:continue
            pose=pose_at(poses,r["t"])
            if not pose:continue
            self.seen[k]=r["id"]
            if (not r["valid"] or r["q"]<.15 or not l or l["id"]!=r["id"]
                    or abs(l["t"]-r["t"])>MAX_SKEW or level(l["area"],refs[k])<.35):
                self.rejected[k]=self.rejected.get(k,0)+1
                continue
            label=direction(pose,side)
            if label is None:continue
            orientation=self.angles(pose)
            turn_at=orientation[axis]*(-sign if axis==0 else sign) if move else 0.
            self.samples[k].append(dict(t=r["t"],id=r["id"],generation=l["generation"],
                label=label,turn=turn_at,px=[r["features"][0]*640,r["features"][1]*480],
                quality=r["q"],opening=level(l["area"],refs[k]),pose=pose["rotation"],
                position=pose["head"],origin=pose[side],target=pose["target"],
                motion=motion(pose),derived=pose.get("derived"),angular=pose["angular"],linear=pose["linear"]))
        if not move:
            if self.elapsed<(4.3 if self.name=="FIX_POINT" else 1.1) or self.held<.28:return
            # Centre here is a reference for the HMD, not a gaze sample.
            # Require both current camera transports, then validate actual pupil
            # motion in every direction and later at the orb fixations.
            if not all(lids.get(k) for k in CAMERAS):return
            if self.name=="FIX_POINT":
                # The orb stays level. Learn the wearer's relaxed pitch/yaw
                # from a stable interval, never from the pre-instruction pose.
                rest=[p for p in poses if f["t"]-p["t"]<=.55 and p["angular"]<=8.
                      and max(map(abs,self.angles(p)))<=12.]
                if len(rest)<5 or rest[-1]["t"]-rest[0]["t"]<.24:return
                angles=np.array([self.angles(p) for p in rest])
                diffs=np.linalg.norm(angles-np.median(angles,axis=0),axis=1)
                if np.percentile(diffs,80)>2.:return
                anchor=rest[int(np.argmin(diffs))]
                self.neutral=rotation(anchor["rotation"])
                self.rest_pitch=median(target_offset(p)[1] for p in rest)
                for side,k in mapping.items():
                    label=direction(anchor,side)
                    if label is None:return self.finish(False,"invalid_anchor")
                    v=[r for r in self.samples[k] if f["t"]-r["t"]<=1.2 and r["angular"]<=8.]
                    self.baseline[k]=dict(label=label,noise=pupil_noise(v))
                self.records[self.name]={k:list(v) for k,v in self.samples.items()}
            return self.finish(True,"head_reference_only")
        if self.elapsed<1.8:return
        # The requested direction is a prompt, not a measurement. Bank a
        # real opposite excursion only if that half-axis is still missing.
        other=PAIR[self.name]
        swap=other in self.todo and self.opposite_held>=.45 and self.peak<4.
        actual=other if swap else self.name
        returned=self.peak-turn>2.
        if not (swap or self.held>=.45 or returned or self.peak>=18.):
            if self.opposite_held>=2.5 and other not in self.todo:
                return self.finish(False,"direction_already_measured")
            return
        d,axis,sign=TURNS[actual]
        measured={k:self.measure(k,d,axis,sign,-1 if swap else 1) for k in CAMERAS}
        if not any(measured.values()):
            if max(self.held,self.opposite_held)>=3.:
                return self.finish(False,"no_coherent_pupil_excursion")
            return
        # A surviving channel may bound the itinerary, never train its peer.
        # Give the second camera a chance before accepting a one-eye range.
        if not all(measured.values()) and self.elapsed<3.2 and not returned:return
        for k,v in measured.items():
            if v:self.results[k][d]=v
        self.records[actual]={k:[dict(r,turn=-r["turn"]) if swap else r for r in v]
                              for k,v in self.samples.items()}
        return self.finish(True,"paired_head_and_pupil" if all(measured.values()) else "single_eye_range_only",actual)

