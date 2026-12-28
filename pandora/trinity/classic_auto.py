"""R9. Small per-camera setup statistics. Only Classic uses the resulting crop."""
from collections import deque
import math
from statistics import median

import cv2
import numpy as np

from .classic_roi import DEFAULT_THRESHOLD, detect, fits, settings
from .eye_dynamics import GAP, level

OPEN_SAMPLES = 20
BASE = DEFAULT_THRESHOLD
OPTIONS = (BASE, BASE-4, BASE+4)
TURNS = ("TURN_LEFT", "TURN_RIGHT", "TURN_UP", "TURN_DOWN")
PHASES = ("RELAX", "FIX_POINT", *TURNS)


def full_frame(size):
    return settings((0, 0, *size), BASE)


def _extent(hist):
    # Quantiles of non-zero pixel coordinates, without allocating coordinate arrays.
    cumulative = np.cumsum(hist.ravel())
    n = int(cumulative[-1])
    if not n:
        return None
    a, b = np.searchsorted(cumulative, [int((n-1)*.01), int((n-1)*.99)], side="right")
    return int(a), int(b)


def visible_box(raw):
    if raw is None or raw.ndim != 2 or raw.dtype != np.uint8:
        return None
    surface = cv2.compare(raw, 0, cv2.CMP_GT)
    x = _extent(cv2.reduce(surface, 0, cv2.REDUCE_SUM, dtype=cv2.CV_32S) // 255)
    y = _extent(cv2.reduce(surface, 1, cv2.REDUCE_SUM, dtype=cv2.CV_32S) // 255)
    return (*x, *y) if x and y else None


def envelope(boxes, size):
    if len(boxes) < OPEN_SAMPLES:
        return None
    lo, hi = np.percentile(boxes, [10, 90], axis=0)
    left, right, top, bottom = lo[0], hi[1], lo[2], hi[3]
    w, h = right-left, bottom-top
    if min(w, h) < 24:
        return None
    px, py = .20*w, max(.30*h, (.60*w-h)/2)
    x, y = max(0,int(left-px)), max(0,int(top-py))
    r, b = min(size[0],int(right+px)+1), min(size[1],int(bottom+py)+1)
    return (x,y,r-x,b-y)


def _supported(candidate, gray, raw, threshold):
    # Evidence for choosing a threshold, never a second gaze detector.
    if not candidate or not candidate["valid"]:
        return None
    x,y,w,h = candidate["box"]
    dark = gray[y:y+h,x:x+w] <= threshold
    density = float(np.count_nonzero(dark & (raw[y:y+h,x:x+w] != 0))) / max(1, int(dark.sum()))
    if density < .5:
        return None
    return (*candidate["center"], float(candidate["q"]))


def probe(frame, raw, candidate, stage):
    """Camera worker only. No full frames or masks cross into the settings history."""
    if stage not in PHASES or raw is None or raw.shape != frame.shape[:2]:
        return None
    box = visible_box(raw)
    if not box:
        return None
    result = {k:candidate[k] for k in ("frame_id","t","generation","size","config")}
    result.update(stage=stage, box=box)
    if stage != "RELAX":
        gray = cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
        scores = {}
        roi, current = candidate["config"]
        for th in OPTIONS:
            c = candidate if th == current else detect(gray,settings(roi,th),
                    candidate["frame_id"], candidate["generation"], candidate["t"])
            scores[th] = _supported(c,gray,raw,th)
        result["scores"] = scores
    return result


def choose_threshold(groups):
    """Require independent improvements, without moving reliable existing centres."""
    tests = [g for g in groups if len(g) >= 8]
    if len(tests) < 2:
        return BASE
    def rate(group, th):
        return sum(x[th] is not None for x in group)/len(group)
    base = [rate(g, BASE) for g in tests]
    if sum(r < .75 for r in base) < 2:
        return BASE
    best, gain = BASE, 0.
    for th in OPTIONS[1:]:
        rates = [rate(g, th) for g in tests]
        diffs = [r-b for r,b in zip(rates,base)]
        if min(diffs) < -.05 or sum(d >= .20 and r >= .80 for d,r in zip(diffs,rates)) < 2:
            continue
        values = [s[th][2] for g in tests for s in g if s[th]]
        shifts = [math.dist(s[th][:2],s[BASE][:2]) for g in tests for s in g if s[th] and s[BASE]]
        if not values or median(values)<.5 or (shifts and median(shifts)>3.):
            continue
        score = sum(diffs)/len(diffs)
        if score > gain:
            best, gain = th, score
    return best


def expand(roi, groups, size):
    # Allow movement into previously unseen regions. Ignore isolated mask fragments.
    x,y,w,h = roi
    right,bottom = x+w,y+h
    for group in groups:
        if len(group)<8:
            continue
        a,b,c,d = np.median([s["box"] for s in group],axis=0)
        pad = 20
        x,y = min(x,max(0,int(a)-pad)), min(y,max(0,int(c)-pad))
        right = max(right,min(size[0],int(b)+pad+1))
        bottom = max(bottom,min(size[1],int(d)+pad+1))
    return x,y,right-x,bottom-y


class AutoEye:
    def __init__(self):
        self.open = deque(maxlen=40)
        self.groups = {}
        self.last = None
        self.config = None
        self.locked = False
        self.reason = "waiting"

    def observe(self, stage, sample, lid, reference=None):
        if self.locked or stage not in PHASES or not sample or not lid:
            return False
        p = sample.get("classic_probe")
        if not p or p["stage"] != stage or p["config"] != sample.get("classic_config"):
            return False
        ident = (lid["generation"],lid["id"],lid["t"])
        if ((p["generation"],p["frame_id"],p["t"]) != ident or
                p["size"] != tuple(sample["frame_size_px"]) or not math.isfinite(lid["t"])):
            return False
        if self.last:
            gen, fid, stamp = self.last
            if gen == ident[0] and (fid >= ident[1] or stamp >= ident[2]):
                return False
            if gen != ident[0] or self.size != p["size"]:
                self.open.clear()
                self.groups.clear()
            elif ident[2]-stamp > GAP:
                self.open.clear()
                self.groups.pop(stage,None)
        self.last, self.size = ident, p["size"]
        if lid["area"]<=0 or lid["iris"]+lid["pupil"]<=0:
            return False
        if stage=="RELAX":
            self.open.append((p["box"],lid["area"]))
        elif self.config == p["config"] and reference and level(lid["area"],reference)>=.55:
            self.groups.setdefault(stage,deque(maxlen=64)).append(p)
        else:
            return False
        return True

    def finish_turn(self, requested, observed):
        # HeadRange may accept the opposite direction first. Keep those
        # probes separate when the user then performs the requested turn.
        if requested in TURNS and observed in TURNS and requested != observed:
            samples = self.groups.pop(requested, None)
            if samples:
                self.groups[observed] = samples

    def natural(self, size, band):
        self.size=size
        boxes = [box for box,area in self.open if band["lo"]<=area<=band["hi"]][-OPEN_SAMPLES:]
        self.accepted_open=len(boxes)
        roi = envelope(boxes,size)
        self.reason = "surface" if roi else "wide_fallback"
        self.config = settings(roi,BASE) if roi else full_frame(size)
        self.groups.clear()
        return self.config

    def initial_rescue(self):
        # An eye for which TH20 almost never works cannot supply a head sweep.
        rows = [p["scores"] for p in self.groups.get("FIX_POINT",())]
        if len(rows)>=24 and sum(bool(r[BASE]) for r in rows)<=.25*len(rows):
            th = choose_threshold([rows[:len(rows)//2],rows[len(rows)//2:]])
            if th!=BASE:
                self.config = settings(self.config[0],th)
                self.reason = "center_rescue"
        return self.config

    def freeze(self):
        if self.locked:
            return self.config
        groups = [self.groups[k] for k in TURNS if k in self.groups]
        roi, th = self.config
        new_roi = expand(roi,groups,self.size) if groups else roi
        if th==BASE:
            th = choose_threshold([[p["scores"] for p in g] for g in groups])
            if th!=BASE:
                self.reason = "repeated_recovery"
        self.config = settings(new_roi,th)
        self.locked = True
        return self.config

    def report(self):
        return dict(config=self.config, locked=self.locked, reason=self.reason,
                    samples=getattr(self,"accepted_open",0), groups={name:dict(n=len(rows),
                    supported={str(th):sum(p["scores"][th] is not None for p in rows)
                               for th in OPTIONS}) for name,rows in self.groups.items()})


class AutoSession:
    """One provisional configuration per automatic channel until validated save."""
    def __init__(self, channels, apply):
        self.eyes = {k: AutoEye() for k in channels}
        self.apply = apply

    def observe(self, stage, raw, lids, references):
        for k,eye in self.eyes.items():
            eye.observe(stage,raw.get(k),lids.get(k),references.get(k))

    def finish(self, stage, refs, raw):
        configs = {}
        for k,eye in self.eyes.items():
            if stage=="RELAX":
                eye.natural(tuple(raw[k]["frame_size_px"]),refs[k]["natural"])
            elif stage=="FIX_POINT":
                eye.initial_rescue()
            elif stage=="done":
                eye.freeze()
            if eye.config is None or not fits(eye.config,tuple(raw[k]["frame_size_px"])):
                return False
            configs[k]=eye.config
        return self.apply(configs)

    def report(self):
        return {k:v.report() for k,v in self.eyes.items()}

