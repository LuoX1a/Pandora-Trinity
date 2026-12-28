"""Read a saved personal profile using only current, synchronized observations."""
import math
from collections import deque

from .ocular_calibration import CAMERAS, MAX_AGE, MAX_SKEW, near_anchor, predict, open_evidence
from . import GAZE_CONTRACT, SEMANTIC_CONTRACT, CLASSIC_CONTRACT
from .eye_dynamics import AREA_CONTRACT, PersonalRuntime


class OcularRuntime:
    def __init__(self):
        self.profile = None
        self.reset()

    def reset(self):
        self.personal = PersonalRuntime()
        self.channels = {}
        self.events = {}
        self.history = {k:deque(maxlen=96) for k in CAMERAS}
        self.last_pair = None
        self.last_output = None

    def _lid(self, k, row, profile):
        base, lid = profile["baseline"][k], profile["lids"][k]
        t = row["t"]
        channel = self.channels.get(k)
        if channel and channel["t"] == t:
            return channel
        if channel and t < channel["t"]:
            return None
        raw = row["opening"]
        lo, mid, hi = lid["closed"], lid["partial"], base.get("max_open",base["open"])
        if not lo < mid < hi:
            return None
        normalized = (.5*(raw-lo)/(mid-lo) if raw <= mid else .5+.5*(raw-mid)/(hi-mid))
        level = min(1., max(0., normalized))
        dt = t-channel["t"] if channel else 0.
        prior = channel if channel and dt <= .14 else None
        support = prior["support"] if prior else None
        if open_evidence(row):
            support = t
        elif support is None or t-support > 1.6 or level > .70:
            self.events.pop(k,None)
            self.channels.pop(k,None)
            self.history[k].clear()
            return None
        if prior:
            level = prior["level"] + (-math.expm1(-dt/.024))*(level-prior["level"])
        shut = prior["shut"] if prior else None
        armed = prior["armed"] if prior else False
        if level >= .63:
            if shut is not None and .045 <= t-shut <= 1.6:
                self.events[k] = (shut, t)
            shut, armed = None, True
        elif level <= .30 and armed and shut is None:
            shut = t
        channel = dict(t=t, level=level, shut=shut, armed=armed, support=support)
        self.channels[k] = channel
        self.history[k].append((t,level))
        return channel

    def update(self, profile, samples, now):
        if self.profile is not profile:
            self.reset()
            self.profile = profile
        if not profile:
            return None
        rows = [samples.get(k) for k in CAMERAS]
        if any(not row or not 0 <= now-row["t"] <= MAX_AGE or
               not near_anchor(row, profile["baseline"][k]) for k,row in zip(CAMERAS, rows)):
            self.reset()
            return None
        if abs(rows[0]["t"]-rows[1]["t"]) > MAX_SKEW:
            return None
        ids = tuple(r["id"] for r in rows)
        if ids == self.last_pair:
            return self.last_output
        channels = {k:self._lid(k,row,profile) for k,row in zip(CAMERAS, rows)}
        if not all(channels.values()):
            return None
        event = None
        for side, k in profile["mapping"].items():
            if k not in self.events:
                continue
            other = CAMERAS[1] if k == CAMERAS[0] else CAMERAS[0]
            start, end = self.events[k]
            peer = self.events.get(other)
            if peer and max(start, peer[0]) <= min(end, peer[1])+.065:
                event = "blink"
                self.events.clear()
                break
            if now-end > .14:
                self.events.pop(k)
                during = [(t,v) for t,v in self.history[other] if start-MAX_SKEW <= t <= end+MAX_SKEW]
                if (during and during[0][0] <= start+MAX_SKEW and during[-1][0] >= end-MAX_SKEW
                        and all(v >= .63 for _,v in during) and not peer):
                    event = "wink_"+side
                break
        legacy_gaze = profile.get("gaze_contract") != GAZE_CONTRACT
        estimates = {k:predict(profile["models"][k],row) if legacy_gaze and channels[k]["level"] > .4 else None
                     for k,row in zip(CAMERAS,rows)}
        fused = None
        if all(v is not None for v in estimates.values()):
            a,b = (estimates[k] for k in CAMERAS)
            if math.dist(a,b) < .6:
                q1,q2 = (max(.01,r["q"]) for r in rows)
                fused = [(x*q1+y*q2)/(q1+q2) for x,y in zip(a,b)]
        self.last_pair = ids
        self.last_output = dict(gaze=fused, event=event, frame_ids=dict(zip(CAMERAS,ids)),
                observed={k:r["t"] for k,r in zip(CAMERAS,rows)},
                eyes={side:dict(camera=k, gaze=estimates[k], openness=channels[k]["level"])
                      for side,k in profile["mapping"].items()})
        return self.last_output


    def update_hybrid(self, profile, gaze_rows, lid_rows, now):
        if not profile or profile.get("gaze_contract") not in ((SEMANTIC_CONTRACT,CLASSIC_CONTRACT) if profile.get("area_contract")==AREA_CONTRACT else (GAZE_CONTRACT,)):
            return None
        if profile.get("area_contract")==AREA_CONTRACT:
            if self.profile is not profile:
                self.reset()
                self.profile=profile
            return self.personal.update(profile,gaze_rows,lid_rows,now)
        lids = self.update(profile, {k:r if r and r.get("kind")=="ritnet_lid" else None
                                     for k,r in lid_rows.items()}, now)
        eyes, ids, times, predictions = {}, {}, {}, {}
        for side,k in profile["mapping"].items():
            row = gaze_rows.get(k)
            point = None
            if row and row.get("kind")=="jeo" and 0 <= now-row["t"] <= MAX_AGE:
                point = predict(profile["models"][k],row)
                ids[k],times[k] = row["id"],row["t"]
                if point is not None:
                    predictions[k] = (point, max(.01,row["q"]))
            eyes[side] = dict(camera=k, gaze=point,
                              openness=lids["eyes"][side]["openness"] if lids else None)
        fused = None
        if len(predictions)==2 and abs(times["eye1"]-times["eye2"])<=MAX_SKEW:
            (a,qa),(b,qb) = (predictions[k] for k in CAMERAS)
            if math.dist(a,b)<.6:
                fused = [(x*qa+y*qb)/(qa+qb) for x,y in zip(a,b)]
        if not predictions and not lids:
            return None
        return dict(eyes=eyes,gaze=fused,event=lids["event"] if lids else None,
                    frame_ids=ids,observed=times,gaze_contract=GAZE_CONTRACT,
                    lid_ids=lids["frame_ids"] if lids else {},lid_times=lids["observed"] if lids else {})


def ocular_snapshot(output):
    """Build OSC fields and their explicit validity, using anatomical channel names."""
    values = dict(active=False, left_x=0., right_x=0., left_y=0., right_y=0.,
                  left_closure=0., right_closure=0., left_squint=0., right_squint=0.,
                  left_wide=0., right_wide=0.)
    keys = set()
    if output:
        for side, eye in output["eyes"].items():
            if eye["openness"] is not None:
                values[side+"_closure"] = 1-eye["openness"]
                keys.add(side+"_lid")
                if eye.get("wide") is not None:
                    values[side+"_wide"]=eye["wide"]
                    keys.add(side+"_wide")
            if output["gaze"] is not None and eye["gaze"] is not None:
                x,y = eye["gaze"]
                values.update({side+"_x":x, side+"_y":-y})
                keys.update((side+"_x",side+"_y"))
        if {"right_lid","left_lid"} <= keys:
            keys.add("combined_lid")
        if output["gaze"] is not None:
            values["active"] = True
            keys.add("combined_y")
    return values, keys
