"""Personal two-camera calibration. Target coordinates are normalized to the observatory."""
import math
from dataclasses import dataclass
from collections import deque

import numpy as np
from . import GAZE_CONTRACT, SEMANTIC_CONTRACT, CLASSIC_CONTRACT


CAMERAS = ("eye1", "eye2")
TARGETS = ((0., 0.), (-.78, 0.), (.78, 0.), (0., -.73), (0., .73),
           (-.72, -.68), (.72, .68), (-.72, .68), (.72, -.68))
CHECKS = ((.08, -.09), (-.52, .45), (.54, -.46))
MIN_FRAMES = 7
MAX_SKEW = .065
MAX_AGE = .20


@dataclass(frozen=True)
class Step:
    kind: str
    text: str
    duration: float
    target: tuple = (0., 0.)
    scale: float = 1.
    side: str = ""


def itinerary():
    return [
        Step("baseline", "Mira el orbe con los ojos abiertos", 3.6),
        Step("wink", "Guiña el ojo izquierdo y vuelve a abrirlo", 4., side="left"),
        Step("wink", "Guiña el ojo derecho y vuelve a abrirlo", 4., side="right"),
        Step("maximum", "Abre ambos ojos cómodamente", 3.2),
        Step("partial", "Entrecierra ambos ojos un momento", 3.8),
        Step("blink", "Parpadea suavemente dos veces", 4.5),
        *(Step("fit", "Sigue el orbe con la mirada", 2., point) for point in TARGETS),
        Step("depth", "Observa cómo el orbe se acerca", 2.8, scale=1.7),
        Step("depth", "Observa cómo el orbe se aleja", 2.8, scale=.65),
        *(Step("check", "Mantén la mirada en el orbe", 2., point) for point in CHECKS),
        Step("check_pair", "Mira el último destello con ambos ojos", 2.4, (.29,.35)),
        Step("check_wink", "Guiña el ojo derecho y vuelve a abrirlo", 4., side="right"),
        Step("check_wink", "Guiña el ojo izquierdo y vuelve a abrirlo", 4., side="left"),
        Step("check_blink", "Parpadea y vuelve a mirar el orbe", 4.)]


def compact(sample):
    """Only fresh measurements. No images, held pupil coordinates or identity assumptions."""
    if not sample or not sample.get("observed_monotonic"):
        return None
    geom = sample.get("ocular_geometry")
    if not geom or geom["clipped"]:
        return None
    return dict(t=sample["observed_monotonic"], id=sample["frame_id"],
                opening=geom["opening"], center=geom["surface_center"], width=geom["width"],
                features=geom["gaze_features"], q=float(sample["quality_score"]),
                valid=sample["tracking_state"] == "valid", state=sample["tracking_state"])


def open_evidence(row):
    return row.get("lid_supported", row["features"] is not None) and row["q"] >= .15


def near_anchor(row, baseline):
    # Lid anchors are semantic surface coordinates, unrelated to a JEO pupil ellipse.
    if row.get("kind") in ("jeo","ritnet_pupil","classic_pupil"):
        return True
    return (math.dist(row["center"], baseline["center"]) < max(.055, baseline["width"]*.65)
            and .30*baseline["width"] < row["width"] < 1.9*baseline["width"])


def cycles(rows, open_ref):
    """Bracket a measured contraction between observed open frames; break on gaps."""
    started = None
    armed = False
    traces = []
    last = None
    for row in rows:
        t, value = row["t"], row["opening"]/open_ref
        if last is None or t-last > .14:
            started, armed = None, False
        if value >= .78:
            if started and .045 <= t-started[0]["t"] <= 1.6:
                traces.append((started[0], min(started, key=lambda p: p["opening"]), row))
            started, armed = None, True
        elif armed and value < .70:
            if started is None:
                started = []
            started.append(row)
        last = t
    return traces


def synchronized(a, b):
    j = 0
    for row in a:
        while j+1 < len(b) and abs(b[j+1]["t"]-row["t"]) <= abs(b[j]["t"]-row["t"]):
            j += 1
        if j < len(b) and abs(b[j]["t"]-row["t"]) <= MAX_SKEW:
            yield row, b[j]
            j += 1


def fit_model(anchors,minimum=len(TARGETS)):
    points = np.array([v for v in anchors.values()])
    targets = np.array(list(anchors))
    if len(targets) < minimum:
        return None
    # Per-target medians give every fixation equal weight. Regularization
    # favors pupil and iris position over shape changes due to eyelid motion.
    if np.linalg.matrix_rank(points[:, :2]-points[:, :2].mean(0), tol=.004) < 2:
        return None
    mean = points.mean(0)
    scale = np.maximum(points.std(0), .025)
    x = (points-mean)/scale
    positions = 2 if x.shape[1] == 6 else 4
    penalty = np.diag([.3]*positions + [6.]*(x.shape[1]-positions))
    weights = np.linalg.solve(x.T@x + penalty, x.T@(targets-targets.mean(0)))
    return dict(mean=mean.tolist(), scale=scale.tolist(), weights=weights.tolist(),
                bias=targets.mean(0).tolist())


HEIGHT_FUSION = "pupil_height_cv_v1"


class HeightStability:
    """Causal quality factor. Retain heights only, never a previous gaze point."""
    def __init__(self):
        self.history = deque(maxlen=12)
        self.clear()

    def clear(self):
        self.history.clear()
        self.last = None
        self.gain = 1.

    def update(self, row, generation=None):
        if not row or not row.get("valid") or row.get("features") is None:
            self.clear()
            return 1.
        t, h = float(row["t"]), float(row["features"][3])
        if not (math.isfinite(t) and 0 < h <= 1.):
            self.clear()
            return 1.
        identity = (row.get("generation",generation), row.get("id"), t)
        if identity == self.last:
            return self.gain
        if self.last and (identity[0] != self.last[0] or t <= self.last[2]
                          or (identity[1] is not None and identity[1] == self.last[1])):
            self.clear()
        while self.history and t - self.history[0][0] > .20:
            self.history.popleft()
        self.history.append((t,h))
        self.last = identity
        self.gain = 1.
        n = len(self.history)
        if n >= 3:
            mean = sum(v for _,v in self.history) / n
            cv2 = sum((v-mean)**2 for _,v in self.history) / (n*mean**2)
            self.gain = 1. / (1. + cv2 / .08**2)
        return self.gain


def fusion_weights(qa, qb, ga, gb):
    """Bound the *relative* change to 5:1, even when both heights fluctuate."""
    floor = .20 * max(ga,gb)
    return qa*max(ga,floor), qb*max(gb,floor)


def valid_edge_adjustment(edge, points):
    known = {tuple(p) for p in points}
    if not (8 <= len(known) and set(TARGETS[:3]) <= known <= set(TARGETS)):
        return False
    x,y = edge["center"]
    if not (abs(x) <= 1.35 and abs(y) <= 1.35 and .15 < edge["vertical_span"] <= 2.7):
        return False
    sides = edge["sides"]
    if not isinstance(sides,dict) or not sides or not set(sides) <= {"left","right"}:
        return False
    for key,side in sides.items():
        dx,dy = side["residual"]
        if not (.1 < side["span"] <= 2.7 and (dx if key=="right" else -dx) > 0
                and math.hypot(.45*dx,.32*dy) <= .105):
            return False
    return True


def valid_vertical_selection(model, points):
    info=model["vertical_selection"]
    if not isinstance(info,dict) or info.get("kind")!="omit_size_v1":
        return False
    known={tuple(p) for p in points}
    if not known<=set(TARGETS) or not 6<=info["folds"]==len(known):
        return False
    rms=np.asarray(info["rms_deg"],dtype=float)
    worst=np.asarray(info["worst_deg"],dtype=float)
    if not (rms.shape==worst.shape==(2,2) and np.all(rms>=0.) and np.all(rms<=worst)
            and np.all(worst<=180.) and np.all(rms[1]+1e-6<rms[0]) and np.all(worst[1]<=worst[0])):
        return False
    return bool(np.all(np.asarray(model["weights"],dtype=float)[2:4,1]==0.))


def valid_classic_projection(info,points):
    """Accept only bounded Classic projections supported by the training report."""
    if (not isinstance(info,dict) or info.get("kind")!="classic_extent_v1"
            or info.get("gain") not in (-.25,.25)
            or tuple(info["size"]) not in ((640,480),(480,640))):
        return False
    known={tuple(p) for p in points}
    if not known<=set(TARGETS) or not 7<=info["folds"]==len(known):
        return False
    before,after=info["jitter_px"]
    if not 0.<=after<=before+1e-9<=info["size"][1]:
        return False
    rms=np.asarray(info["rms_deg"],dtype=float)
    worst=np.asarray(info["worst_deg"],dtype=float)
    return bool(rms.shape==worst.shape==(2,2) and np.all(rms>=0.) and np.all(rms<=worst)
                and np.all(worst<=180.) and np.all(worst[1]<=worst[0])
                and rms[1,0]<.98*rms[0,0] and rms[1,1]+1e-6<rms[0,1])


def predict(model, row):
    return _projection(model,row,False)


def display_edge(model,row):
    """Only for a hollow VR indicator. Never use in a profile, OSC or validation."""
    return _projection(model,row,True)


def _projection(model,row,edge_only):
    if not model or not row or not row["valid"] or row["features"] is None:
        return None
    features=np.array(row["features"],dtype=float)
    if "classic_shape" in model:
        lim=model["classic_shape"]
        if (row.get("kind")!="classic_pupil" or features.shape!=(6,)
                or (features[2]>lim["width_max"] and features[4]<lim["fill_min"])):
            return None
    if "classic_projection" in model:
        c=model["classic_projection"]
        if (row.get("kind")!="classic_pupil" or tuple(row.get("frame_size_px") or ())!=tuple(c["size"])
                or features.shape!=(6,) or not (0.<features[2]<=1. and 0.<features[3]<=1.)):
            return None
        # Calibration feature only. Keep the observed centre intact for Classic and Qt.
        w,h=c["size"]
        features[1]+=c["gain"]*(features[2]*w/h-features[3])
    x = (features-model["mean"])/model["scale"]
    if "lateral_curve" in model:
        # Only the added curvature saturates past the measured horizontal span.
        # The other six inputs and the out-of-domain guard remain unchanged.
        c=model["lateral_curve"]
        bounded=min(c["high"],max(c["low"],float(x[0])))
        x=np.append(x,bounded*bounded-c["mean_square"])
    value = x @ model["weights"] + model["bias"]
    if not np.isfinite(value).all():
        return None
    if abs(value).max()>1.35:
        return (value*(1.35/abs(value).max())).tolist() if edge_only else None
    edge = model.get("edge_adjustment")
    if edge:
        cx,cy = edge["center"]
        dist = value[0]-cx
        side = edge["sides"].get("left" if dist < 0 else "right")
        if side:
            # Estimate from the current prediction alone. Fade towards the
            # meridian and away from the calibrated horizontal fixation.
            vertical = (value[1]-cy)/edge["vertical_span"]
            gain = .5 * min(1.,abs(dist)/side["span"]) * max(0.,1.-vertical**2)
            value += gain * np.asarray(side["residual"])
            if not np.isfinite(value).all():
                return None
            if abs(value).max()>1.35:
                return (value*(1.35/abs(value).max())).tolist() if edge_only else None
    return None if edge_only else value.tolist()


class Calibration:
    def __init__(self):
        self.steps = itinerary()
        self.index = 0
        self.rows = {k: deque(maxlen=180) for k in CAMERAS}
        self.last = {}
        self.baseline = {}
        self.mapping = {}
        self.lids = {}
        self.anchors = {k: {} for k in CAMERAS}
        self.models = {}
        self.checked = {k: {} for k in CAMERAS}
        self.depth = {}
        self.pair_error = None
        self.partial = {}
        self.repair_message = ""
        self.pending = set(CAMERAS)
        self.problem = ""
        self.complete = False

    @property
    def step(self):
        return self.steps[self.index]

    def add(self, camera, row, start, now):
        if not row or camera not in CAMERAS:
            return
        t = row["t"]
        # Ignore the moving target and allow fixation after it settles.
        if t < start+.7 or not 0 <= now-t <= MAX_AGE:
            return
        if t <= self.last.get(camera, -1):
            return
        self.last[camera] = t
        self.rows[camera].append(row)

    def restart_step(self):
        for rows in self.rows.values():
            rows.clear()
        self.problem = ""

    def finish(self):
        step = self.step
        kept = {k: [r for r in self.rows[k] if k not in self.baseline or near_anchor(r, self.baseline[k])]
                for k in CAMERAS}
        if step.kind in ("wink", "check_wink", "blink", "check_blink", "depth", "check_pair"):
            ok = self._bilateral(step, kept)
            if not ok and step.kind != "depth":
                self.problem = ("Mantén ambos ojos en el punto y repite" if step.kind == "check_pair"
                                else "Ajusta las cámaras y repite este gesto")
                return False
        else:
            for camera in tuple(self.pending):
                if self._per_eye(step, camera, kept[camera]):
                    self.pending.remove(camera)
            if self.pending:
                missing = " y ".join(k.replace("eye", "Ojo ") for k in sorted(self.pending))
                self.problem = f"{missing} · ajusta el encuadre y repite este punto"
                return False
        self.index += 1
        self.pending = set(CAMERAS)
        self.restart_step()
        self.complete = self.index == len(self.steps)
        if not self.complete and self.step.side in CAMERAS:
            self.pending = {self.step.side}
        return True

    def _per_eye(self, step, k, rows):
        good = [r for r in rows if open_evidence(r)]
        if step.kind == "baseline":
            if len(good) < MIN_FRAMES or sum(r["valid"] for r in good) < 3:
                return False
            levels = np.array([r["opening"] for r in good])
            centers = np.array([r["center"] for r in good])
            center = np.median(centers,axis=0)
            width = float(np.median([r["width"] for r in good]))
            scatter = float(np.median(np.linalg.norm(centers-center,axis=1)))
            if scatter > width*.25:
                return False
            self.baseline[k] = dict(open=float(np.median(levels)), center=center.tolist(),width=width,
                center_scatter=scatter,opening_p10=float(np.percentile(levels,10)),
                opening_p90=float(np.percentile(levels,90)))
            return self.baseline[k]["open"] > .001
        if step.kind == "maximum":
            if len(good) < MIN_FRAMES:
                return False
            self.baseline[k]["max_open"] = max(self.baseline[k]["open"],
                float(np.percentile([r["opening"] for r in good],90)))
            return True
        if step.kind == "partial":
            reference = self.baseline[k]["open"]
            levels = [r["opening"] for r in rows if .30*reference < r["opening"] < .82*reference]
            if len(levels) < 3:
                return False
            self.partial[k] = float(np.median(levels))
            return True
        if step.kind == "fit":
            if len(good) < MIN_FRAMES or sum(r["valid"] for r in good) < 3:
                return False
            self.anchors[k][step.target] = np.median([r["features"] for r in good], axis=0)
            if len(self.anchors[k]) == len(TARGETS):
                model = fit_model(self.anchors[k])
                if not model:
                    # Resample this eye's spatial anchors when there is no
                    # identifiable two-dimensional response at all.
                    self.anchors[k].clear()
                    self._repair_targets(k, TARGETS)
                    return True
                self.models[k] = model
            return True
        errors = [math.dist(p, step.target) for r in good if (p := predict(self.models.get(k), r)) is not None]
        if len(errors) < MIN_FRAMES:
            return False
        error = float(np.median(errors))
        if error > .30 or float(np.percentile(errors,90)) > .45:
            nearest = min(TARGETS, key=lambda point: math.dist(point, step.target))
            self._repair_targets(k, [nearest])
            return True
        self.checked[k][str(step.target)] = error
        return True

    def _repair_targets(self, camera, points):
        # Keep the other eye and its passed validation. Targeted repairs are
        # ordinary steps. Recheck all holdouts for the newly fitted eye.
        self.checked[camera].clear()
        self.repair_message = camera.replace("eye", "Ojo ") + " · ajusta el visor para repetir esta región"
        extra = [Step("fit", "Sigue el orbe para ajustar este ojo", 2., p, side=camera) for p in points]
        extra += [Step("check", "Comprueba el punto con la mirada", 2., p, side=camera) for p in CHECKS]
        self.steps[self.index+1:self.index+1] = extra

    def _bilateral(self, step, rows):
        pairs = list(synchronized(rows["eye1"], rows["eye2"]))
        if step.kind == "check_pair":
            from .ocular_runtime import OcularRuntime
            runtime = OcularRuntime()
            profile = dict(baseline=self.baseline,lids=self.lids,models=self.models,mapping=self.mapping)
            errors = []
            for a,b in pairs:
                obs = runtime.update(profile, dict(eye1=a,eye2=b), max(a["t"],b["t"]))
                if obs and obs["gaze"] is not None:
                    errors.append(math.dist(obs["gaze"],step.target))
            if len(errors) < MIN_FRAMES:
                return False
            self.pair_error = float(np.median(errors))
            return self.pair_error <= .30 and float(np.percentile(errors,90)) <= .45
        if step.kind == "depth":
            disparity = []
            for a, b in pairs:
                if a["valid"] and b["valid"] and a["features"] and b["features"]:
                    left, right = (a,b) if self.mapping["left"] == "eye1" else (b,a)
                    lx = predict(self.models.get(self.mapping["left"]),left)
                    rx = predict(self.models.get(self.mapping["right"]),right)
                    if lx is not None and rx is not None:
                        disparity.append(lx[0]-rx[0])
            self.depth[str(step.scale)] = dict(pairs=len(disparity), horizontal_target_plane_disparity=
                float(np.median(disparity)) if len(disparity) >= MIN_FRAMES else None)
            return True
        traces = {k: cycles(rows[k], self.baseline[k]["open"]) for k in CAMERAS}
        if step.kind in ("wink", "check_wink"):
            responding = []
            for k, other in (CAMERAS, CAMERAS[::-1]):
                for begin, trough, end in traces[k]:
                    peer = [r for r in rows[other] if abs(r["t"]-trough["t"]) <= MAX_SKEW]
                    if (trough["opening"] < .55*self.baseline[k]["open"] and peer
                        and all(r["opening"] > .75*self.baseline[other]["open"] and open_evidence(r) for r in peer)):
                        responding.append(k)
                        break
            if len(responding) != 1:
                return False
            camera = responding[0]
            other_side = "right" if step.side == "left" else "left"
            if self.mapping.get(other_side) == camera or self.mapping.get(step.side, camera) != camera:
                if step.kind == "wink":
                    # Contradiction in the initial identification. Repeat this
                    # side first and confirm the opposite one, keeping baseline.
                    self.mapping.clear()
                    side_label = "izquierdo" if other_side == "left" else "derecho"
                    self.steps[self.index+1:self.index+1] = [
                        Step("wink",f"Guiña el ojo {side_label} y vuelve a abrirlo",4.,side=other_side)]
                return False
            if step.kind == "check_wink" and not self._confirmed_event(step,pairs):
                return False
            self.mapping[step.side] = camera
            return True
        for t1 in traces["eye1"]:
            for t2 in traces["eye2"]:
                if abs(t1[1]["t"]-t2[1]["t"]) > .12:
                    continue
                if any(tr[1]["opening"] >= .55*self.baseline[k]["open"] for k,tr in zip(CAMERAS,(t1,t2))):
                    continue
                if step.kind == "blink" and any(tr[1]["opening"] >= self.partial[k]
                        for k,tr in zip(CAMERAS,(t1,t2))):
                    continue
                if step.kind.startswith("check") and not self._confirmed_event(step, pairs):
                    continue
                if step.kind == "blink":
                    for k,(begin,trough,end) in zip(CAMERAS,(t1,t2)):
                        self.lids[k] = dict(closed=trough["opening"], partial=self.partial[k],
                            close_rate=(begin["opening"]-trough["opening"])/max(.01,trough["t"]-begin["t"]),
                            reopen_rate=(end["opening"]-trough["opening"])/max(.01,end["t"]-trough["t"]))
                return True
        return False

    def _confirmed_event(self, step, pairs):
        from .ocular_runtime import OcularRuntime
        runtime = OcularRuntime()
        profile = dict(baseline=self.baseline,lids=self.lids,models=self.models,mapping=self.mapping)
        expected = "blink" if step.kind == "check_blink" else "wink_"+step.side
        for a,b in pairs:
            observation = runtime.update(profile, dict(eye1=a,eye2=b), max(a["t"],b["t"]))
            if observation and observation["event"] == expected:
                return True
        return False

    def profile(self):
        if not self.complete or any(len(self.checked[k]) != len(CHECKS) for k in CAMERAS):
            return None
        return dict(version=1, mapping=self.mapping.copy(), baseline=self.baseline.copy(),
                    lids=self.lids.copy(), models=self.models.copy(),
                    validation=self.checked.copy(), binocular_error=self.pair_error, perceptual_depth=self.depth.copy())


def usable_profile(profile):
    """Validate serialized coefficients before applying a saved personal calibration."""
    try:
        if profile["version"] != 1 or {profile["mapping"][s] for s in ("left","right")} != set(CAMERAS):
            return False
        personal=profile.get("gaze_contract") in (SEMANTIC_CONTRACT,CLASSIC_CONTRACT)
        if "fusion" in profile and (profile["fusion"] != HEIGHT_FUSION or not personal):
            return False
        one=personal and profile.get("gaze_mode")=="monocular"
        if one:
            if len(profile["models"])!=1 or not set(profile["models"])<=set(CAMERAS) or profile["binocular_error"] is not None:
                return False
        elif not 0 <= profile["binocular_error"] <= .30:
            return False
        for k in CAMERAS:
            base, lid = (profile[field][k] for field in ("baseline","lids"))
            if not (0 <= lid["closed"] < lid["partial"] < base["open"] <= 1
                    and base["open"] <= base.get("max_open",base["open"]) <= 1
                    and (profile.get("area_contract")=="raw_area_natural_closed_v1" or
                         (0 < base["width"] <= 1 and len(base["center"]) == 2
                          and all(0 <= v <= 1 for v in base["center"])))):
                return False
            if one and k not in profile["models"]:continue
            model=profile["models"][k]
            if "classic_shape" in model:
                limits=model["classic_shape"]
                excluded=[tuple(p) for p in model["excluded_shapes"]]
                kept={tuple(p) for p in profile["fit_points"][k]}
                if (profile.get("gaze_contract")!=CLASSIC_CONTRACT
                        or not 0.<limits["width_max"]<=1. or not 0.<=limits["fill_min"]<=.75
                        or len(excluded)!=len(set(excluded)) or not set(excluded)<=set(TARGETS)-kept
                        or len(kept)+len(excluded)<7):
                    return False
            if "classic_projection" in model and (profile.get("gaze_contract")!=CLASSIC_CONTRACT or
                    profile.get("fusion")!=HEIGHT_FUSION or
                    not valid_classic_projection(model["classic_projection"],profile["fit_points"][k])):
                return False
            if "edge_adjustment" in model and (profile.get("fusion") != HEIGHT_FUSION or
                    not valid_edge_adjustment(model["edge_adjustment"],profile["fit_points"][k])):
                return False
            n = 6 if personal or profile.get("gaze_contract")==GAZE_CONTRACT else 12
            curved="lateral_curve" in model
            if curved:
                c=model["lateral_curve"]
                if (not personal or
                        {tuple(pt) for pt in profile["fit_points"][k]}!=set(TARGETS) or
                        not -3.<=c["low"]<0<c["high"]<=3. or
                        not 0<c["mean_square"]<=1.000001 or
                        not 0<=c["loo_deg"]<c["linear_loo_deg"]<=180 or
                        not 0<=c["worst_deg"]<=c["linear_worst_deg"]<=180):
                    return False
            for field,shape in (("weights",(n+int(curved),2)),("mean",(n,)),("scale",(n,)),("bias",(2,))):
                array = np.asarray(model[field],dtype=float)
                if array.shape != shape or not np.isfinite(array).all():
                    return False
                if field == "scale" and (array <= 0).any():
                    return False
            if "vertical_selection" in model and (profile.get("fusion")!=HEIGHT_FUSION or
                    not valid_vertical_selection(model,profile["fit_points"][k])):
                return False
            errors = profile["validation"][k]
            if any(not 0 <= errors[str(p)] <= .30 for p in CHECKS):
                return False
        return True
    except (KeyError, TypeError, ValueError, OverflowError):
        return False

