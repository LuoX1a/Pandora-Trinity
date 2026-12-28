"""Trinity's stereoscopic calibration labels use head-local rays, Unity metres and host seconds."""
import math

import numpy as np
from . import SEMANTIC_CONTRACT as GAZE_CONTRACT, CLASSIC_CONTRACT
from .eye_dynamics import references_ok, AREA_CONTRACT, SIZE
from .head_range import valid_range
from .dot_range import valid_dot_range
from .ritnet_inference import INPUT_CONTRACT, INPUT_WIDTH, INPUT_HEIGHT

from .ocular_calibration import (Calibration, CAMERAS, CHECKS, MIN_FRAMES, TARGETS, Step,
                                HEIGHT_FUSION, HeightStability, fusion_weights,
                                fit_model, near_anchor, predict, synchronized, usable_profile, open_evidence)

SCALE = np.array([.45, -.32])
MEDIAN_LIMIT = 3.0
P90_LIMIT = 6.0


def contract_problem(sample):
    """Admit current full-frame measurements. A measured eyelid can outlive pupil visibility."""
    if not sample or sample.get("input_contract") != INPUT_CONTRACT:
        return "contrato de entrada incorrecto"
    raw = sample.get("segmentation_raw")
    if not isinstance(raw,np.ndarray) or raw.ndim!=2 or raw.dtype!=np.uint8:
        return "máscara RAW ausente o mal formada"
    h,w=raw.shape
    if min(h,w)<24 or tuple(sample.get("frame_size_px") or ())!=(w,h):
        return "dimensiones de máscara incompatibles"
    scale=min(INPUT_WIDTH/w,INPUT_HEIGHT/h)
    nw,nh=max(1,round(w*scale)),max(1,round(h*scale))
    expected=(0,0,w,h,(INPUT_WIDTH-nw)//2,(INPUT_HEIGHT-nh)//2,nw,nh)
    if tuple(sample.get("input_mapping") or ())!=expected:
        return "transformación del fotograma incompatible"
    return ""


def verified_eye(sample):
    if contract_problem(sample):
        return None
    geom=sample.get("ocular_geometry")
    if not geom or geom["clipped"]:
        return None
    frac=geom.get("fractions") or ()
    if len(frac)!=3:
        return None
    if (frac[1]>0 and frac[2]>0 and sample.get("geometry_valid") and sample.get("tracking_state")=="valid"
            and geom.get("gaze_features") and not sample.get("held_observation")):
        return sample
    # Only current connected surface evidence can contribute a lid-only sample.
    # This branch cannot supply gaze features or a pupil position to a fit.
    if frac[0]<=0 or not 0<geom["opening"]<1:
        return None
    return dict(sample,ocular_geometry=dict(geom,gaze_features=None),quality_score=0.,
                tracking_state="lid_only",held_observation=None)


def vector(raw, keys="xyz"):
    arr = np.array([float(raw[k]) for k in keys])
    if not np.isfinite(arr).all():
        raise ValueError("Pose XR no finita")
    return arr


def local_direction(frame, side):
    origin = vector(frame[side])
    diff = vector(frame["target"]) - origin
    q = vector(frame["rotation"], "xyzw")
    if abs(np.linalg.norm(q)-1) > .015:
        raise ValueError("Cuaternión XR inválido")
    # Rotation by the inverse unit quaternion, keeping Unity's +Z forward.
    u = -q[:3]
    ray = diff + 2*np.cross(u, np.cross(u, diff) + q[3]*diff)
    if ray[2] < .12:
        return None
    return (ray[:2]/ray[2]/SCALE).tolist()


def ray(coords):
    v = np.array([coords[0]*SCALE[0], coords[1]*SCALE[1], 1.])
    return v/np.linalg.norm(v)


def angle(v, w):
    return float(np.degrees(np.arccos(np.clip(v @ w,-1,1))))


def metrics(errors):
    return dict(median_deg=float(np.median(errors)), p90_deg=float(np.percentile(errors,90)), n=len(errors))


def _curve_candidate(anchors,linear):
    """One extra even term for horizontal eccentricity, fitted independently per eye."""
    samples=np.asarray(list(anchors.values()),dtype=float)
    z=(samples-linear["mean"])/linear["scale"]
    x=z[:,0]
    second=float(np.mean(x*x))
    if not (min(x)<0<max(x)) or second<1e-6:return None
    design=np.column_stack((z,x*x-second))
    targets=np.asarray(list(anchors),dtype=float)
    penalty=np.diag([.3,.3,6.,6.,6.,6.,2.])
    weights=np.linalg.solve(design.T@design+penalty,design.T@(targets-targets.mean(0)))
    return dict(linear,weights=weights.tolist(),
                lateral_curve=dict(low=float(x.min()),high=float(x.max()),mean_square=second))


def fit_pupil_model(anchors,minimum=6):
    """Select using training fixations alone. Never use alignment or validation labels."""
    linear=fit_model(anchors,minimum=minimum)
    if linear is None or len(anchors)!=len(TARGETS) or len(linear["mean"])!=6:
        return linear
    # Compare on the exact same excluded directions, re-estimating feature
    # scales and clipping bounds in each fold. Any missing fold keeps R4.
    errors=[]
    for label,features in anchors.items():
        other={key:v for key,v in anchors.items() if key!=label}
        base=fit_model(other,minimum=8)
        if base is None:return linear
        curve=_curve_candidate(other,base)
        row=dict(features=features,valid=True)
        values=[predict(m,row) for m in (base,curve)]
        if any(v is None for v in values):return linear
        errors.append([angle(ray(v),ray(label)) for v in values])
    rms=np.sqrt(np.mean(np.square(errors),axis=0))
    worst=np.max(errors,axis=0)
    if not (rms[1]<.95*rms[0] and worst[1]<=worst[0]):return linear
    result=_curve_candidate(anchors,linear)
    if result is None:return linear
    result["lateral_curve"].update(loo_deg=float(rms[1]),linear_loo_deg=float(rms[0]),
                                    worst_deg=float(worst[1]),linear_worst_deg=float(worst[0]))
    return result


def _vertical_without_size(model,anchors):
    """Refit only elevation. Keep the R6 horizontal coefficients and feature layout."""
    points=np.asarray(list(anchors.values()),dtype=float)
    z=(points-model["mean"])/model["scale"]
    weights=np.asarray(model["weights"],dtype=float).copy()
    columns=[0,1,4,5]
    penalties=[.3,.3,6.,6.]
    if "lateral_curve" in model:
        z=np.column_stack((z,z[:,0]**2-model["lateral_curve"]["mean_square"]))
        columns.append(6)
        penalties.append(2.)
    design=z[:,columns]
    target=np.asarray(list(anchors),dtype=float)[:,1]-model["bias"][1]
    weights[:,1]=0.
    weights[columns,1]=np.linalg.solve(design.T@design+np.diag(penalties),design.T@target)
    return dict(model,weights=weights.tolist())


def adaptive_vertical(model,anchors):
    """Compare two elevation models using this camera's training directions only.

    No per-user constants, chronological alignment, validation labels or samples
    from the other eye. Keep the existing model if any fold lacks support.
    """
    if (not model or len(model["mean"])!=6 or not 6<=len(anchors)<=len(TARGETS)
            or "edge_adjustment" in model or "vertical_selection" in model):
        return model
    errors=[]
    for label,features in anchors.items():
        # A five-point fold is diagnostic only. It can never become a profile.
        rest={k:v for k,v in anchors.items() if k!=label}
        base=fit_model(rest,minimum=5)
        if base and "lateral_curve" in model:
            base=_curve_candidate(rest,base)
        if not base:return model
        row=dict(valid=True,features=features)
        fold=[]
        for candidate in (base,_vertical_without_size(base,rest)):
            v=predict(candidate,row)
            if v is None:return model
            elevation=math.degrees(math.atan(v[1]*SCALE[1])-math.atan(label[1]*SCALE[1]))
            fold.append([angle(ray(v),ray(label)),abs(elevation)])
        errors.append(fold)
    rms=np.sqrt(np.mean(np.square(errors),axis=0))
    worst=np.max(errors,axis=0)
    if not (np.all(rms[1]+1e-6<rms[0]) and np.all(worst[1]<=worst[0])):
        return model
    result=_vertical_without_size(model,anchors)
    if any(predict(result,dict(valid=True,features=v)) is None for v in anchors.values()):
        return model
    result["vertical_selection"]=dict(kind="omit_size_v1",folds=len(anchors),
                                      rms_deg=rms.tolist(),worst_deg=worst.tolist())
    return result


def lateral_adjustment(model, anchors, nominal):
    """Partial correction only for repeatable underreach at a measured lateral anchor.

    Nominal targets identify cardinal directions. Actual head-local rays define
    the scale, offset and residual. No validation or opposite-camera rows enter.
    """
    if not model or len(anchors)<8 or len(anchors)!=len(nominal) or len(model["mean"])!=6:
        return model
    keys=list(anchors)
    center=[i for i,p in enumerate(nominal) if tuple(p)==(0,0)]
    horizontal=[i for i,p in enumerate(nominal) if p[1]==0 and p[0]!=0]
    if len(center)!=1 or len(horizontal)!=2 or not min(nominal[i][0] for i in horizontal)<0<max(nominal[i][0] for i in horizontal):
        return model
    labels=np.asarray(keys,dtype=float)
    if not np.isfinite(labels).all() or np.max(abs(labels))>1.35:
        return model
    cx,cy=labels[center[0]]
    # Keep the horizontal adjustment out of the neighbouring diagonal
    # fixations. The nearest diagonal sets the radius in this eye's frame.
    offsets=[float(labels[i,1]-cy) for i,(x,y) in enumerate(nominal) if x and y]
    if not offsets or not min(offsets)<0<max(offsets):
        return model
    vertical=min(map(abs,offsets))
    if vertical<=.15:
        return model
    sides={}
    for i in horizontal:
        sign=1 if nominal[i][0]>0 else -1
        if i!=int(np.argmax(sign*labels[:,0])) or sign*(labels[i,0]-cx)<=.15:
            return model
        row=dict(valid=True,features=anchors[keys[i]])
        point=predict(model,row)
        if point is None:continue
        span=sign*(point[0]-cx)
        delta=labels[i]-point
        if span<=.1 or sign*delta[0]<=0 or np.linalg.norm(delta*SCALE)>.105:
            continue
        # Require the same error direction when the anchor is omitted.
        other={k:v for k,v in anchors.items() if k!=keys[i]}
        held=fit_model(other,minimum=6)
        if held and "lateral_curve" in model:
            held=_curve_candidate(other,held)
        if held and "vertical_selection" in model:
            held=_vertical_without_size(held,other)
        estimate=predict(held,row)
        if estimate is None:continue
        check=labels[i]-estimate
        if sign*check[0]<=0 or check[1]*delta[1]<0:continue
        sides["right" if sign>0 else "left"]=dict(span=float(span),residual=delta.tolist())
    if not sides:return model
    return dict(model,edge_adjustment=dict(center=[float(cx),float(cy)],vertical_span=vertical,sides=sides))


def classic_anchor(rows):
    """Summarise paired extents before taking medians. Never store camera frames."""
    if len(rows)<MIN_FRAMES or any(r.get("kind")!="classic_pupil" or not r.get("valid") for r in rows):
        return None
    sizes={tuple(r.get("frame_size_px") or ()) for r in rows}
    if len(sizes)!=1 or not sizes<={(640,480),(480,640)}:
        return None
    w,h=sizes.pop()
    f=np.asarray([r["features"] for r in rows],dtype=float)
    if (f.shape!=(len(rows),6) or not np.isfinite(f).all() or np.any(f<0) or np.any(f>1)
            or np.any(f[:,2:4]<=0)):
        return None
    # Symmetric hypotheses for a shortened vertical extent. The two cameras
    # may see opposite edges. This is never a change to the measured pupil.
    extent=f[:,2]*w/h-f[:,3]
    values={g:f[:,1]+g*extent for g in (-.25,0.,.25)}
    return ((w,h),{g:float(np.median(v)) for g,v in values.items()},
            {g:float(np.var(v)*h*h) for g,v in values.items()})


def _classic_errors(anchors,shape):
    """Compare like-for-like layouts. Refit means, scales and coefficients in every fold."""
    errors=[]
    for label,features in anchors.items():
        rest={k:v for k,v in anchors.items() if k!=label}
        m=fit_model(rest,minimum=6)
        if m and "lateral_curve" in shape:
            m=_curve_candidate(rest,m)
        if not m:return None
        if "vertical_selection" in shape:
            m=_vertical_without_size(m,rest)
        v=predict(m,dict(valid=True,features=features))
        if v is None:return None
        elevation=math.degrees(math.atan(v[1]*SCALE[1])-math.atan(label[1]*SCALE[1]))
        errors.append((angle(ray(v),ray(label)),abs(elevation)))
    return np.sqrt(np.mean(np.square(errors),axis=0)),np.max(errors,axis=0)


def classic_shape_limits(anchors):
    """One vote per fixation. A merged shadow can be both very wide and sparse."""
    if len(anchors)<7:return None
    features=np.asarray(list(anchors.values()),dtype=float)
    if features.shape!=(len(anchors),6) or not np.isfinite(features).all():return None
    values=features[:,[2,4]]
    mid=np.median(values,axis=0)
    if (mid<=0).any() or (mid>1).any():return None
    mad=np.median(np.abs(values-mid),axis=0)*1.4826
    margin=np.maximum(3.5*mad,.25*mid)
    return dict(width_max=float(min(1.,mid[0]+margin[0])),
                fill_min=float(max(0.,mid[1]-margin[1])))


def fit_classic(anchors,nominal,summaries):
    limits=classic_shape_limits(anchors)
    if not limits or len(anchors)!=len(nominal) or len(anchors)!=len(summaries):
        return _fit_classic(anchors,nominal,summaries)
    kept={}
    positions=[]
    groups=[]
    excluded=[]
    for (label,v),point,group in zip(anchors.items(),nominal,summaries):
        if v[2]>limits["width_max"] and v[4]<limits["fill_min"]:
            excluded.append(list(point))
            continue
        kept[label]=v
        positions.append(point)
        groups.append(group)
    if excluded and (len(kept)<6 or (0.,0.) not in positions or
                     not all(min(p[i] for p in positions)<0<max(p[i] for p in positions) for i in (0,1))):
        return None
    model=_fit_classic(kept,positions,groups)
    if not model:return None
    return dict(model,classic_shape=limits,excluded_shapes=excluded)


def _fit_classic(anchors,nominal,summaries):
    """One camera's training fixations only. Always retain R7 when evidence is weak."""
    base=adaptive_vertical(fit_pupil_model(anchors,minimum=6),anchors)
    fallback=lateral_adjustment(base,anchors,nominal)
    if (not base or len(anchors)<7 or len(anchors)!=len(nominal)
            or len(summaries)!=len(anchors) or not all(summaries)):
        return fallback
    sizes={s[0] for s in summaries}
    if len(sizes)!=1:return fallback
    size=sizes.pop()
    reference=_classic_errors(anchors,base)
    if reference is None:return fallback
    best,best_error=fallback,float("inf")
    for gain in (-.25,.25):
        # A better spatial fit must not amplify frame-to-frame noise during
        # fixation. Each training direction receives one vote, however long.
        jitter=[math.sqrt(sum(s[2][g] for s in summaries)/len(summaries)) for g in (0.,gain)]
        if jitter[1]>jitter[0]+1e-9:continue
        adjusted={k:np.array(v,dtype=float) for k,v in anchors.items()}
        for f,(_,values,_) in zip(adjusted.values(),summaries):
            f[1]=values[gain]
        if any(not 0.<f[1]<1. for f in adjusted.values()):continue
        result=_classic_errors(adjusted,base)
        if result is None:continue
        rms,worst=result
        if not (rms[0]<.98*reference[0][0] and rms[1]+1e-6<reference[0][1]
                and np.all(worst<=reference[1]) and rms[0]<best_error):
            continue
        candidate=adaptive_vertical(fit_pupil_model(adjusted,minimum=6),adjusted)
        if not candidate or any((key in base)!=(key in candidate)
                                for key in ("lateral_curve","vertical_selection")):continue
        candidate=lateral_adjustment(candidate,adjusted,nominal)
        if any(predict(candidate,dict(valid=True,features=f)) is None for f in adjusted.values()):
            continue
        info=dict(kind="classic_extent_v1",size=list(size),gain=gain,folds=len(anchors),jitter_px=jitter,
                  rms_deg=[reference[0].tolist(),rms.tolist()],worst_deg=[reference[1].tolist(),worst.tolist()])
        best,best_error=dict(candidate,classic_projection=info),rms[0]
    return best


def vertical_reference(model,rows,kind="ritnet_pupil"):
    """Single, bounded alignment before validation. Never update during use."""
    if not model or not rows:return None
    clean=[]
    last=-math.inf
    for r in rows:
        if (r.get("kind")!=kind or r.get("label") is None or r["q"]<.15
                or r["t"]<=last):continue
        value=predict(model,r)
        if value is None:continue
        last=r["t"]
        clean.append((last,value,r["label"]))
    if (len(clean)<MIN_FRAMES or len(clean)<.55*len(rows)
            or clean[-1][0]-clean[0][0]<.20):return None
    residual=np.array([np.subtract(label,v) for _,v,label in clean])
    center=np.median(residual,axis=0)
    spread=float(np.percentile([angle(ray(v),ray(center)) for v in residual],90))
    if spread>3. or angle(ray(center),ray((0.,0.)))>P90_LIMIT:return None
    adjusted=dict(model,bias=[model["bias"][0],model["bias"][1]+float(center[1])])
    info=dict(n=len(clean),delta_y=float(center[1]),spread_deg=spread,first_t=clean[0][0],last_t=last,
              observed_y=float(np.median([v[1] for _,v,_ in clean])),
              requested_y=float(np.median([v[1] for _,_,v in clean])))
    if kind=="classic_pupil" and "classic_projection" in model:
        info["spread_y"]=float(np.percentile(abs(residual[:,1]-center[1]),90))
    return adjusted,info


def vertical_consensus(original, probes, *, paired=True,classic=False):
    """One fixed vertical offset per camera. A probe never consumes a holdout."""
    if not original or "center" not in probes:
        return None
    c=probes["center"]
    delta=c["delta_y"]
    margin=0.
    reason="center_only"
    # Positive label y points down. Require actual movement away from centre
    # in both directions, including when the Quest has moved a little.
    if all(p in probes for p in ("up","down")):
        pair=[(probes["up"],-1),(probes["down"],1)]
        if all((p["requested_y"]-c["requested_y"])*sign>.12 and
               (p["observed_y"]-c["observed_y"])*sign>.12 for p,sign in pair):
            delta=float(np.median([delta,probes["up"]["delta_y"],probes["down"]["delta_y"]]))
            reason="three_vertical_fixations"
        else:
            reason="center_only_inconsistent_excursion"
    elif paired and len(probes)==2:
        # A single extra fixation may corroborate a signed offset. It cannot
        # alone introduce one. Use a fixed shift, never extrapolate a gain.
        name="up" if "up" in probes else "down"
        p=probes[name]
        sign=-1 if name=="up" else 1
        shift=p["delta_y"]
        separation=angle(ray((0.,delta)),ray((0.,shift)))
        if ((p["requested_y"]-c["requested_y"])*sign>.12 and
            (p["observed_y"]-c["observed_y"])*sign>.12 and
            shift*delta>0 and separation<=MEDIAN_LIMIT and
            # A numerically nonzero shift on a motionless centre is not
            # corroboration. Require both offsets above noise and a 0.25° floor.
            all(angle(ray((0.,v["delta_y"])),ray((0.,0.)))>max(.25,v["spread_deg"]) for v in (c,p))):
            # With a single supporting vertical probe, only correct the
            # common part of the offsets measured by Classic at both points.
            delta=min((delta,shift),key=abs) if classic else .5*(delta+shift)
            if (classic and "classic_projection" in original and "spread_y" in c
                    and "spread_y" in p and c.get("n",0)>=MIN_FRAMES):
                # With only one corroborating direction, discount the excess
                # vertical scatter of the central reading. Never reverse a shift.
                margin=min(abs(delta),max(0.,c["spread_y"]-p["spread_y"])/math.sqrt(c["n"]))
                delta=math.copysign(abs(delta)-margin,delta)
            reason="center_plus_"+name
    corrected=dict(original,bias=[original["bias"][0],original["bias"][1]+delta])
    info=dict(c,delta_y=delta,method=reason,probes=dict(probes))
    if margin:info["scatter_margin_y"]=margin
    return corrected,info


def passes(report):
    return (report["n"] >= MIN_FRAMES and 0 <= report["median_deg"] <= MEDIAN_LIMIT and
            report["median_deg"] <= report["p90_deg"] <= P90_LIMIT)


def coverage(points):
    known={tuple(p) for p in points}
    return (known<=set(TARGETS) and len(known)>=6 and (0.,0.) in known and
            all(min(p[i] for p in known)<0<max(p[i] for p in known) for i in (0,1)))


def independent_pass(v):
    return (passes(v) and .55<=v["valid_fraction"]<=1 and 0<=v["jitter_deg"]<=3.
            and .15<=v["median_quality"]<=1)


def vr_profile_ok(p):
    if not references_ok(p) or not usable_profile(p) or p.get("gaze_contract") not in (GAZE_CONTRACT,CLASSIC_CONTRACT) or p.get("presentation") != "unity_openxr_stereo_v1" or p.get("input_contract")!=INPUT_CONTRACT:
        return False
    try:
        direct=valid_dot_range(p.get("head_range"))
        if direct:
            if p["gaze_contract"]!=CLASSIC_CONTRACT:return False
            for k in CAMERAS:
                ref=p["references"][k]
                if (ref["partial_source"]!="measured_descent" or ref["closed"]["mid_px"]!=ref["squint"]
                        or ref["closed"]["descent_count"]<2 or ref["closed"]["count"]<14):
                    return False
        elif not valid_range(p.get("head_range")):return False
        single="single_winks" in p
        if single and not direct:return False
        active=set(p["models"])
        if p["gaze_mode"]=="binocular":
            if active!=set(CAMERAS) or not passes(p["binocular_angular"]) or not 0<=p["binocular_angular"]["disagreement_deg"]<=4.:
                return False
            if not all(p["perceptual_depth"][key]["n"]>=MIN_FRAMES for key in ("0.8","3.0")):return False
        elif p["gaze_mode"]=="monocular":
            if len(active)!=1 or p["binocular_angular"] or p["perceptual_depth"]:return False
        else:return False
        return (all(coverage(p["fit_points"][k]) and independent_pass(p["final_eye"][k]) and
                    all(independent_pass(p["angular"][k][str(target)]) for target in CHECKS) for k in active)
                and p["stereo_depth_calibrated"] is False
                and p["validated_gestures"][:3] == ["bilateral","partial_descent" if direct else "squint","blink"]
                and len(p["validated_gestures"])==(5 if single else 7)
                and all(sorted(p["validated_gestures"][i:i+2])==["left","right"] for i in ((3,) if single else (3,5))))
    except (KeyError, TypeError, ValueError):
        return False


class VRCalibration(Calibration):
    def __init__(self,*,classic=False):
        super().__init__()
        self.kind="classic_pupil" if classic else "ritnet_pupil"
        self.contract=CLASSIC_CONTRACT if classic else GAZE_CONTRACT
        self.steps=[s for s in self.steps if s.kind in ("fit","depth","check","check_pair")]
        self.refs={}
        self.confirmations=[]
        self.labels = {k:{} for k in CAMERAS}
        self.angular = {k:{} for k in CAMERAS}
        self.binocular = {}
        self.gestures = []
        self.audit = {}
        self.repairs = {}
        self.repairing = set()
        self.repair_limit = False
        self.head_range=None
        self.flex=False
        self.admitted=set()
        self.final_eye={}
        self.vertical_alignment={}
        self.unaligned={}
        self.probes={k:{} for k in CAMERAS}
        self.classic_summaries={k:{} for k in CAMERAS}

    def request_repair(self,k,points):
        # A failed holdout can otherwise recursively insert a complete new
        # validation itinerary on every pass. Limit repairs per eye per run.
        if self.repairs.get(k,0)>=2:
            self.repair_limit=True
            return False
        self.repairs[k]=self.repairs.get(k,0)+1
        self.repairing.add(k)
        self.angular[k].clear()
        self._repair_targets(k,points)
        return True

    def take_exercises(self,ex):
        self.flex=True
        if not any(s.kind=="align_y" for s in self.steps):
            first=next(i for i,s in enumerate(self.steps) if s.kind=="depth")
            self.steps[first:first]=[Step("align_y","",1.8),
                                     Step("align_up","",1.45,(0.,-.50)),
                                     Step("align_down","",1.45,(0.,.50))]
        self.refs=ex.refs
        self.single_winks=getattr(ex,"single_winks",{})
        self.confirmations=ex.confirmations
        self.mapping=dict(ex.confirmations[0])
        self.gestures=["bilateral","partial_descent" if getattr(ex,"compact",False) else "squint","blink"]+[
            part.lower() for part in ex.sequence if part in ("LEFT","RIGHT")]
        for k,r in self.refs.items():
            self.baseline[k]=dict(open=r["natural"]["value"]/SIZE)
            self.lids[k]=dict(closed=r["closed"]["value"]/SIZE,partial=r["squint"]/SIZE)

    @property
    def meters(self):
        s = self.step
        if s.kind == "fit":
            return (1.5,.8,3.)[TARGETS.index(s.target)%3]
        if s.kind == "depth":
            return .8 if s.scale>1 else 3.
        if s.kind == "check":
            return (1.5,3.,.8)[CHECKS.index(s.target)]
        return 1.5 if s.kind in ("align_y","align_up","align_down","check_pair") else 0.

    def _per_eye(self, step, k, rows):
        usable=[r for r in rows if r.get("kind")==self.kind and r["valid"] and r["features"] and r["q"]>=.15 and r.get("label") is not None]
        if len(usable)<MIN_FRAMES:
            return False
        if step.kind=="fit":
            features=np.median([r["features"] for r in usable],axis=0)
            label=tuple(np.median([r["label"] for r in usable],axis=0))
            if self.flex:
                # A sensor repeating the same pupil cannot cover distant rays.
                for target,old in self.anchors[k].items():
                    if (target!=step.target and angle(ray(label),ray(self.labels[k][target]))>MEDIAN_LIMIT
                            and np.linalg.norm((features[:2]-old[:2])*[640,480])<2.):
                        return False
            self.anchors[k][step.target]=features
            self.labels[k][step.target]=label
            if self.kind=="classic_pupil" and self.flex:
                self.classic_summaries[k][step.target]=classic_anchor(usable)
            if self.flex:
                return True
            if len(self.anchors[k])==len(TARGETS):
                pairs={self.labels[k][key]:features for key,features in self.anchors[k].items()}
                model=fit_model(pairs)
                if model is None:
                    if not self.request_repair(k,TARGETS):
                        return False
                    self.anchors[k].clear()
                    self.labels[k].clear()
                    self.models.pop(k,None)
                else:
                    self.models[k]=model
            return True
        estimates=[(v,r) for r in usable if (v:=predict(self.models.get(k),r)) is not None]
        errors=[angle(ray(v),ray(r["label"])) for v,r in estimates]
        if len(errors)<MIN_FRAMES:
            return False
        value=metrics(errors)
        residuals=np.array([np.asarray(v)-r["label"] for v,r in estimates])
        median_ray=ray(np.median(residuals,axis=0))
        jitter=[angle(ray(r),median_ray) for r in residuals]
        value.update(valid_fraction=len(estimates)/len(rows),median_quality=float(np.median([r["q"] for _,r in estimates])),
                     jitter_deg=float(np.percentile(jitter,90)))
        if not passes(value) or value["jitter_deg"]>3. or value["valid_fraction"]<.55:
            if self.flex:return False
            return self.request_repair(k,[min(TARGETS,key=lambda p: math.dist(p,step.target))])
        if step.kind=="check_pair":
            self.final_eye[k]=value
            return True
        self.angular[k][str(step.target)]=value
        # Existing runtime's profile schema also requires target-plane error.
        self.checked[k][str(step.target)]=float(np.median([math.dist(v,r["label"]) for r in usable
                                            if (v:=predict(self.models.get(k),r)) is not None]))
        return True

    def _bilateral(self, step, rows):
        if step.kind in ("depth","check_pair"):
            errors,disparity,disagreement=[],[],[]
            histories=[HeightStability(),HeightStability()]
            for a,b in synchronized(rows["eye1"],rows["eye2"]):
                if any(r.get("kind")!=self.kind for r in (a,b)): continue
                gains=[h.update(r) if self.flex else 1. for h,r in zip(histories,(a,b))]
                pred=[predict(self.models.get(k),r) for k,r in zip(CAMERAS,(a,b))]
                if None in pred or a.get("label") is None or b.get("label") is None:
                    continue
                if math.dist(*pred)>=.6: continue
                weights=fusion_weights(max(.01,a["q"]),max(.01,b["q"]),*gains)
                measured=np.average(pred,axis=0,weights=weights)
                actual=np.average([a["label"],b["label"]],axis=0,weights=weights)
                errors.append(angle(ray(measured),ray(actual)))
                disparity.append(angle(ray(pred[0]),ray(pred[1])))
                residual=np.subtract(np.subtract(pred[0],a["label"]),np.subtract(pred[1],b["label"]))
                disagreement.append(angle(ray(residual),ray((0,0))))
            if len(errors)<MIN_FRAMES:
                return False
            if step.kind=="depth":
                agreement=metrics(errors)
                if not passes(agreement):return False
                self.depth[str(self.meters)]=dict(**agreement,interocular_angle_deg=float(np.median(disparity)),
                                                  observation_only=True)
                return True
            self.binocular=metrics(errors)
            self.binocular["disagreement_deg"]=float(np.median(disagreement))
            if not passes(self.binocular) or self.binocular["disagreement_deg"]>4.:
                return False
            self.pair_error=math.tan(math.radians(self.binocular["median_deg"]))/.32
            return True
        ok=super()._bilateral(step,rows)
        if ok and step.kind.startswith("check_"):
            self.gestures.append(step.kind)
        return ok

    def finish_independent(self):
        """No row, feature vector or validation score crosses camera boundaries."""
        step=self.step
        self.admitted=set()
        if step.kind=="fit":
            for k in self.pending:
                if self._per_eye(step,k,self.rows[k]):
                    self.admitted.add(k)
            if not self.admitted:
                self.problem="no_verified_direction"
                return False
            if self.steps[self.index+1].kind!="fit":
                for k in CAMERAS:
                    if coverage(self.anchors[k]):
                        pairs={self.labels[k][key]:v for key,v in self.anchors[k].items()}
                        if self.kind=="classic_pupil" and len(pairs)==len(self.anchors[k]):
                            summaries=[self.classic_summaries[k].get(t) for t in self.anchors[k]]
                            model=fit_classic(pairs,list(self.anchors[k]),summaries)
                        else:
                            model=fit_pupil_model(pairs,minimum=6)
                            model=lateral_adjustment(model,pairs,list(self.anchors[k]))
                        if model is not None:self.models[k]=model
                if not self.models:
                    # Recover only the unmeasured training positions.
                    if self.repairs.get("coverage",0)>=2:
                        self.problem="insufficient_spatial_coverage"
                        self.repair_limit=True
                        return False
                    self.repairs["coverage"]=self.repairs.get("coverage",0)+1
                    missing=[p for p in TARGETS if any(p not in self.anchors[k] for k in CAMERAS)]
                    if not missing:
                        self.problem="no_2d_response"
                        self.repair_limit=True
                        return False
                    self.steps[self.index+1:self.index+1]=[Step("fit","",2.,p) for p in missing]
        elif step.kind=="align_y":
            self.unaligned=self.models.copy()
            for k in self.pending:
                result=vertical_reference(self.models.get(k),self.rows[k],self.kind)
                if result:
                    self.probes[k]={"center":result[1]}
                    self.models[k],self.vertical_alignment[k]=vertical_consensus(self.unaligned[k],self.probes[k],classic=self.kind=="classic_pupil")
                    self.admitted.add(k)
            if not self.admitted:
                self.problem="unstable_central_reference"
                return False
            # A missing second eye gets no offset. It still needs its own
            # independent holdouts to participate in a validated profile.
        elif step.kind in ("align_up","align_down"):
            # Supplemental probes are optional. Missing / noisy samples never
            # earn an offset, replace a check or cause a new calibration loop.
            name=step.kind.split("_")[1]
            for k in self.pending:
                if "center" not in self.probes[k]:continue
                result=vertical_reference(self.unaligned.get(k),self.rows[k],self.kind)
                if result:
                    self.probes[k][name]=result[1]
                    self.admitted.add(k)
                if name=="down":
                    self.models[k],self.vertical_alignment[k]=vertical_consensus(self.unaligned[k],self.probes[k],classic=self.kind=="classic_pupil")
            if not self.admitted:self.problem="optional_vertical_probe_unavailable"
        elif step.kind=="depth":
            if len(self.models)==2 and self._bilateral(step,self.rows):
                self.admitted=set(CAMERAS)
            else:
                if not any(sum(bool(r["valid"]) for r in self.rows[k])>=MIN_FRAMES for k in self.models):
                    self.problem="no_valid_eye_at_distance"
                    return False
                self.problem="depth_unavailable"
        else:
            for k in self.pending:
                if self._per_eye(step,k,self.rows[k]):
                    self.admitted.add(k)
            if not self.admitted:
                self.problem="holdout_failed"
                return False
            if step.kind=="check_pair":
                paired=(len(self.admitted)==2 and all(key in self.depth for key in ("0.8","3.0"))
                        and self._bilateral(step,self.rows))
                if not paired:
                    # No binocular claim. Keep exactly one independently
                    # verified model, chosen by worst holdout error.
                    best=min(sorted(self.admitted),key=lambda k:max(
                        [v["p90_deg"] for v in self.angular[k].values()]+[self.final_eye[k]["p90_deg"]]))
                    self.admitted={best}
                    self.models={best:self.models[best]}
                    self.binocular={}
                    self.depth={}
                    self.pair_error=None
        self.index+=1
        if len(self.models)==1:
            while self.index<len(self.steps) and self.steps[self.index].kind=="depth":
                self.index+=1
        self.complete=self.index==len(self.steps)
        if not self.complete:
            nxt=self.step
            if nxt.kind=="fit":
                self.pending={k for k in CAMERAS if nxt.target not in self.anchors[k]}
            elif nxt.kind in ("depth","align_y","align_up","align_down"):
                self.pending=set(self.models)
            else:
                required=CHECKS.index(nxt.target) if nxt.kind=="check" else len(CHECKS)
                self.pending={k for k in self.models if len(self.checked[k])==required}
        return True

    def finish(self):
        self.repairing.clear()
        self.repair_limit=False
        if self.flex:
            return self.finish_independent()
        # The desktop itinerary allows skipping depth. VR requires paired evidence at both distances.
        if self.step.kind=="depth":
            kept={k:[r for r in self.rows[k] if near_anchor(r,self.baseline[k])] for k in CAMERAS}
            if not self._bilateral(self.step,kept):
                self.problem="Se necesita una fijación binocular a esta distancia."
                return False
        return super().finish()

    def profile(self):
        if self.flex and self.complete:
            p=dict(version=1,mapping=self.mapping.copy(),baseline=self.baseline.copy(),lids=self.lids.copy(),
                   models=self.models.copy(),validation={k:self.checked[k] for k in self.models},
                   vertical_alignment={k:v for k,v in self.vertical_alignment.items() if k in self.models},
                   binocular_error=self.pair_error,perceptual_depth=self.depth.copy(),
                   gaze_mode="binocular" if len(self.models)==2 else "monocular",
                   fusion=HEIGHT_FUSION,final_eye=self.final_eye,
                   fit_points={k:[pt for pt in self.anchors[k] if list(pt) not in self.models[k].get("excluded_shapes",[])]
                               for k in self.models})
        else:
            p=super().profile()
        if p:
            if getattr(self,"single_winks",{}):p["single_winks"]=self.single_winks
            p.update(gaze_contract=self.contract,presentation="unity_openxr_stereo_v1",input_contract=INPUT_CONTRACT,angular=self.angular,binocular_angular=self.binocular,
                     area_contract=AREA_CONTRACT,references=self.refs,confirmations=self.confirmations,head_range=self.head_range,
                     validated_gestures=self.gestures,stereo_depth_calibrated=False,
                     coordinates="head_local_tangent_xy_scaled_0.45_minus0.32",
                     clock="host_monotonic_mjpeg_receipt_pre_render")
        return p

