"""Fix 15. Absolute, oriented RAW counts. No pixels are reclassified here."""
from collections import deque
from statistics import median
from math import isfinite, exp
from . import CLASSIC_CONTRACT

from .ocular_calibration import (CAMERAS, MAX_AGE, MAX_SKEW, predict, HeightStability,
                                 HEIGHT_FUSION, fusion_weights)

AREA_CONTRACT = "raw_area_natural_closed_v1"
SIZE = 640*480
GAP = .22
# Unique paired masks. Timeouts can abort an attempt, never approve it.
CLOSED_PAIRS = 14
REOPEN_PAIRS = 10


def surface(sample, previous):
    counts = sample.get("raw_class_areas_px")
    if not counts or len(counts)!=4 or sum(counts)!=SIZE or min(counts)<0:
        return None
    _, sclera, iris, pupil = map(int, counts)
    area = sclera+iris+pupil
    now = sample["observed_monotonic"]
    gen = sample["source_generation"]
    same = previous and previous["generation"] == gen
    if same and sample["frame_id"]==previous["id"]:
        return previous
    dt = now-previous["t"] if same else None
    if same and (dt<=0 or sample["frame_id"]<previous["id"]):
        return None
    contiguous = bool(same and dt<=GAP)
    return dict(id=sample["frame_id"],generation=gen,t=now,area=area,sclera=sclera,
                iris=iris,pupil=pupil,kind="raw_area",dt=dt,continuous=contiguous,
                delta=area-previous["area"] if contiguous else None)


def band(values, scale):
    center = median(values)
    noise = median(abs(v-center) for v in values)*1.4826
    margin = max(1., .045*scale, 3*noise)
    return dict(value=center,mad_sigma=noise,lo=max(0,center-margin),
                hi=min(SIZE,center+margin),count=len(values))


def level(area, ref):
    low,high = ref["closed"]["value"],ref["natural"]["value"]
    return min(1.,max(0.,(area-low)/(high-low)))


def widen(area, ref):
    start = ref["natural"]["hi"]
    return min(1.,max(0.,(area-start)/(ref["wide"]-start))) if ref.get("wide") else None


def valid_wink(event,side,camera,refs):
    if not (isinstance(event,dict) and event["side"]==side and event["camera"]==camera
            and event["reopened"] is True
            and event["pairs"]==10 and event["open_pairs"]>=3
            and event["first"]<event["last"]<event["reopen_id"]
            and event["generation"]==event["reopen_generation"]):
        return False
    if "window" not in event:
        # Saved R14/R14.1 single-round profiles used the strict open-peer rule.
        return (event["evidence"]=="open_peer" and 0<=event["low_max"]<=.28
                and .68<=event["peer_min"]<=1.)
    # Replay the very same gate that emitted the sound. No video, no gaze
    # coordinates and no second threshold for the opposite eyelid at save time.
    seq=event["window"]
    if not isinstance(seq,list) or not 8<=len(seq)<=64:return False
    peer=CAMERAS[1] if camera==CAMERAS[0] else CAMERAS[0]
    for i,pair in enumerate(seq):
        if abs(pair[camera]["t"]-pair[peer]["t"])>MAX_SKEW:return False
        for k in CAMERAS:
            r=pair[k]
            if not (0<=r["area"]<=SIZE and isfinite(r["t"])):return False
            if r["generation"]!=seq[0][k]["generation"]:return False
            if i and (r["id"]<=seq[i-1][k]["id"] or not 0<r["t"]-seq[i-1][k]["t"]<=GAP):
                return False
    last=seq[-1][camera]
    if (event["last"]!=last["id"] or event["generation"]!=last["generation"]
            or level(last["area"],refs[camera])>.26):return False
    if event["evidence"]=="open_peer":
        return (len(seq)==10 and level(seq[-1][peer]["area"],refs[peer])>=.53
                and sum(level(r[camera]["area"],refs[camera])<=.28 and
                        level(r[peer]["area"],refs[peer])>=.53 for r in seq)>=8)
    span=min(seq[-1][k]["t"] for k in CAMERAS)-min(seq[0][k]["t"] for k in CAMERAS)
    return (event["evidence"] in ("partial_peer","paired_semantic_pupil") and .5<=span<=.601
            and partial_witness(seq,camera,peer,refs))


def references_ok(p):
    try:
        if p["area_contract"]!=AREA_CONTRACT:
            return False
        mapping=p["mapping"]
        if set(mapping)!={"left","right"} or set(mapping.values())!=set(CAMERAS):
            return False
        # Newly recorded profiles carry one independent event per side.
        if "single_winks" in p:
            if (p["confirmations"]!=[mapping] or set(p["single_winks"])!=set(mapping)
                    or any(not valid_wink(p["single_winks"][side],side,k,p["references"]) for side,k in mapping.items())):
                return False
        elif p["confirmations"]!=[mapping]*2:
            return False
        for k in CAMERAS:
            r=p["references"][k]
            n,c=r["natural"],r["closed"]
            if not (n["count"]>=18 and c["count"]>=8 and r["blink_count"]>=2
                    and r["reopened"] and 0<=c["lo"]<=c["value"]<c["hi"]<r["squint"]<n["lo"]
                    <n["value"]<=n["hi"]<=SIZE and c["value"]<.60*n["value"]):
                return False
            if r.get("wide") is not None and not n["hi"]<r["wide"]<=SIZE:
                return False
            if (p["baseline"][k]["open"]!=n["value"]/SIZE or
                    p["lids"][k]["closed"]!=c["value"]/SIZE or p["lids"][k]["partial"]!=r["squint"]/SIZE):
                return False
            if not all(isfinite(v["mad_sigma"]) and v["mad_sigma"]>=0 for v in (n,c)):
                return False
        return True
    except (KeyError, ValueError, TypeError):
        return False


class Signal:
    """Never arm a closed eye on startup or after a camera gap."""
    def __init__(self):
        self.previous=None
        self.shut=None
        self.armed=False
        self.descending=False
        self.last=None

    def update(self,row,ref,now):
        if not row or not 0<=now-row["t"]<=MAX_AGE:
            self.__init__()
            return None
        prev = self.previous
        if prev and prev["generation"]==row["generation"] and prev["id"]==row["id"]:
            return dict(self.last,blink=False) if self.last else None
        if prev and prev["generation"]==row["generation"] and (row["t"]<=prev["t"] or row["id"]<=prev["id"]):
            return None
        if prev and (not row["continuous"] or prev["generation"]!=row["generation"] or
                     not 0<row["t"]-prev["t"]<=GAP):
            self.__init__()
        self.previous=row
        a=row["area"]
        op=level(a,ref)
        if a>=ref["natural"]["lo"] or op>=.78:
            self.armed=True
        if self.armed and 0<op<.78:
            self.descending=True
        # A blank alone is ambiguous. A drop followed by a low plateau can reach zero.
        if not self.armed or (a==0 and not self.descending and self.shut is None):
            self.last=None
            return None
        blink=False
        if op<=.23 or a<=ref["closed"]["hi"]:
            if self.shut is None:
                self.shut=row["t"]
        elif op>=.64:
            if self.shut is not None:
                blink=.025<=row["t"]-self.shut<=.8
            self.shut=None
            self.descending=False
        self.last=dict(openness=op,wide=widen(a,ref),closed=self.shut is not None,blink=blink)
        return self.last


class LidStabilizer:
    """Condition presentation values only. One update per camera exposure."""
    def __init__(self):
        self.history={}

    def apply(self, eyes, rows):
        for eye in eyes.values():
            k=eye["camera"]
            raw=eye["raw_openness"]=eye["openness"]
            row=rows.get(k)
            if raw is None or not row:
                self.history.pop(k,None)
                continue
            token=(row["generation"],row["id"])
            prev=self.history.get(k)
            value=raw
            if prev and token==prev[0]:
                value=prev[2]
            elif prev and token[0]==prev[0][0] and row["continuous"] and 0<row["t"]-prev[1]<=GAP:
                # Small jitter settles gradually. Fast motion and lid state
                # crossings pass at once, without delaying a blink or wink.
                change=abs(raw-prev[2])
                if change<.22 and eye["closed"]==prev[3]:
                    tau=.075*max(.10,1-change/.22)
                    value=raw+(prev[2]-raw)*exp(-(row["t"]-prev[1])/tau)
            self.history[k]=(token,row["t"],value,eye["closed"])
            eye["openness"]=value
        a,b=eyes["left"],eyes["right"]
        if a["openness"] is None or b["openness"] is None or a["closed"]!=b["closed"]:
            return
        if abs(rows[a["camera"]]["t"]-rows[b["camera"]]["t"])>MAX_SKEW:
            return
        delta=b["openness"]-a["openness"]
        gap=max(abs(delta),abs(b["raw_openness"]-a["raw_openness"]))
        # Full agreement through 4 percentage points, taper to zero by 12.
        mix=min(1.,max(0.,(.12-gap)/.08))
        a["openness"]+=.5*mix*delta
        b["openness"]-=.5*mix*delta


class PersonalRuntime:
    def __init__(self):
        self.channels={k:Signal() for k in CAMERAS}
        self.stabilizer=LidStabilizer()
        self.fixations={}
        self.height_history={k:HeightStability() for k in CAMERAS}
        self.recent={}
        self.peer_open={}

    def _fixation(self, k, row, point):
        # Small fluctuations only. Do not average across a saccade, a wink,
        # different generations, or an interruption in tracking.
        token=(row["generation"],row["id"])
        prev=self.fixations.get(k)
        if prev and token==prev[0]:
            return prev[2]
        if prev and token[0]==prev[0][0] and 0<row["t"]-prev[1]<=.12:
            from math import dist
            shift=dist(point,prev[2])
            if shift<.06:
                tau=.045*min(1.,max(.08,(.06-shift)/.04))
                weight=exp(-(row["t"]-prev[1])/tau)
                point=[p+(q-p)*weight for p,q in zip(point,prev[2])]
        self.fixations[k]=(token,row["t"],point)
        return point

    def update(self,profile,gaze,lids,now):
        kind="classic_pupil" if profile.get("gaze_contract")==CLASSIC_CONTRACT else "ritnet_pupil"
        eyes,points,ids,times,lid_ids,lid_times={},{},{},{},{},{}
        event=None
        for side,k in profile["mapping"].items():
            history=self.height_history[k]
            row=lids.get(k)
            state=self.channels[k].update(row,profile["references"][k],now)
            eye=eyes[side]=dict(camera=k,openness=None,closed=None,wide=None,gaze=None)
            if not state:
                self.recent.pop(k,None)
                history.clear()
                continue
            eye.update(state)
            lid_ids[k],lid_times[k]=row["id"],row["t"]
            if state["blink"]:
                self.recent[k]=row["t"]
            pupil=gaze.get(k)
            if (state["closed"] or state["openness"]<.35 or not pupil or pupil["kind"]!=kind
                    or (kind=="classic_pupil" and pupil.get("generation")!=row["generation"])
                    or pupil["id"]!=row["id"] or not .15<=pupil["q"]<=1.
                    or not 0<=now-pupil["t"]<=MAX_AGE or abs(pupil["t"]-row["t"])>MAX_SKEW):
                history.clear()
                continue
            point=predict(profile["models"].get(k),pupil)
            if point is not None:
                ids[k],times[k]=pupil["id"],pupil["t"]
                gain=history.update(pupil,row["generation"]) if profile.get("fusion")==HEIGHT_FUSION else 1.
                points[side]=(point,max(.01,pupil["q"]),gain)
            else:
                history.clear()
        if len(self.recent)==2 and abs(self.recent["eye1"]-self.recent["eye2"])<=.16:
            event="blink"
            self.recent.clear()
        for side,k in profile["mapping"].items():
            peer=eyes["left" if side=="right" else "right"]
            if eyes[side]["closed"] or k in self.recent:
                self.peer_open[k]=self.peer_open.get(k,True) and (peer["openness"] or 0)>.53
            else:
                self.peer_open.pop(k,None)
            if k in self.recent and now-self.recent[k]>.16:
                self.recent.pop(k)
                if self.peer_open.get(k) and all((e["openness"] or 0)>.6 for e in eyes.values()):
                    event="wink_"+side
        fused=None
        mode="invalid"
        for side,eye in eyes.items():
            eye["measured_gaze"]=points[side][0] if side in points else None
            k=eye["camera"]
            if side not in points:
                self.fixations.pop(k,None)
            else:
                point,q,gain=points[side]
                points[side]=(self._fixation(k,lids[k],point),q,gain)
        if len(points)==2 and abs(times["eye1"]-times["eye2"])<=MAX_SKEW:
            from math import dist
            (a,qa,ga),(b,qb,gb)=points.values()
            if dist(eyes["left"]["measured_gaze"],eyes["right"]["measured_gaze"])<.6 and dist(a,b)<.6:
                qa,qb=fusion_weights(qa,qb,ga,gb)
                fused=[(x*qa+y*qb)/(qa+qb) for x,y in zip(a,b)]
                mode="binocular"
                for side in points:
                    eyes[side]["gaze"]=points[side][0]
        elif points:
            # One current calibrated direction drives both virtual eyes.
            # A missing observation does not become a measured wink or closure.
            side=max(points,key=lambda s:times[eyes[s]["camera"]])
            fused=points[side][0]
            mode="monocular_"+side
            for e in eyes.values():
                e["gaze"]=list(fused)
        self.stabilizer.apply(eyes,lids)
        return dict(eyes=eyes,gaze=fused,mode=mode,event=event,frame_ids=ids,observed=times,
                    lid_ids=lid_ids,lid_times=lid_times,gaze_contract=profile["gaze_contract"])


def partial_witness(recent,k,peer,refs):
    """Only a sustained, asymmetric contraction can propose a side.
    A proposal still needs reopening and the opposite gesture on the other channel.
    No JEO coordinates and no absolute pixel constants enter this decision.
    """
    if not recent:
        return False
    low,other=refs[k]["closed"],refs[peer]["closed"]
    # Compare like with like. The old test compared an iris area with the
    # maximum *total* residual area and rejected a visible, partially open eye.
    noise=max(other["mad_sigma"],(other["hi"]-other["value"])/3)
    required=max(other["hi"]+noise,refs[peer]["squint"])
    if median(r[k]["area"] for r in recent)>low["hi"]:
        return False
    if median(r[peer]["area"] for r in recent)<required:
        # The other lid can hide most sclera while leaving a real pupil visible.
        # Evidence is restricted to this gesture. It never changes openness,
        # never supplies gaze coordinates and never assigns a side on its own.
        open_pupil=refs[peer]["natural"].get("pupil",0)
        shut_pupil=other.get("pupil_hi")
        if not open_pupil or shut_pupil is None or open_pupil<=shut_pupil:
            return False
        minimum=shut_pupil+(open_pupil-shut_pupil)*.5
        def joint(r):
            a,b=r[k],r[peer]
            return (b.get("pupil_supported") and b.get("pupil",0)>=minimum
                    and b["area"]>other["value"]+noise
                    and a["area"]<=low["hi"] and not a.get("pupil_supported")
                    and a.get("pupil",0)<=low.get("pupil_hi",0))
        votes=[r for r in recent if joint(r)]
        return (len(votes)>=max(5,.65*len(recent)) and
                abs(votes[0][peer]["t"]-votes[-1][peer]["t"])>=.28)
    def pigment(x):
        return x.get("iris",0)+x.get("pupil",0)
    floor=other.get("pigment_hi",noise)
    support=sum(pigment(r[peer])>floor and r[peer]["area"]>other["hi"] and
                r[k]["area"]<=low["hi"]+low["mad_sigma"] for r in recent)
    # If both contract, require corroboration on the opposite eye. A JEO
    # candidate on background can never corroborate or prove a closure.
    visible=sum((r[peer].get("pupil_supported") or r[peer].get("pupil",0)>other.get("pupil_hi",noise))
                and pigment(r[peer])>floor and r[peer]["area"]>other["hi"] for r in recent)
    return support>=.65*len(recent) and visible>=max(3,.30*len(recent))


class Exercises:
    """Paired evidence, bounded windows. Durations are active, presented time."""
    sequence=("INTRO","AUDIO_INTRO","AUDIO_OK","AUDIO_RETRY","RELAX","CLOSE_SLOW","REOPEN",
              "SQUINT","BLINK","LEFT","OPEN_ONE","RIGHT","OPEN_ONE","LEFT","OPEN_ONE",
              "RIGHT","OPEN_ONE","WIDEN","HEAD","GAZE")
    held=("CLOSE_SLOW","LEFT","RIGHT")
    requires_open=("CLOSE_SLOW","SQUINT","LEFT","RIGHT","WIDEN")

    def __init__(self,compact=False):
        self.compact=compact
        self.refs={k:{} for k in CAMERAS}
        self.confirmations=[{}] if compact else [{},{}]
        self.proposed={}
        self.pending=None
        self.index=0
        self.sequence=[s for s in self.sequence if not compact or s not in
                       ("AUDIO_INTRO","AUDIO_OK","AUDIO_RETRY","SQUINT","WIDEN","HEAD")]
        if compact:
            self.sequence=["RELAX","CLOSE_SLOW","REOPEN","BLINK",
                           "LEFT","OPEN_ONE","RIGHT","OPEN_ONE","GAZE"]
        self.single_winks={}
        self.center_samples=0
        self.intros=tuple(self.sequence[:self.sequence.index("RELAX")])
        self.first_wink=self.sequence.index("LEFT")
        self.initial_sequence=self.sequence.copy()
        self.conflicts=0
        self.misses=0
        self.events=deque(maxlen=80)
        self.records={}
        self.reset()

    @property
    def name(self):
        return self.sequence[self.index] if self.index<len(self.sequence) else ""

    def reset(self):
        self.buffer=deque(maxlen=360)
        self.descent={k:deque(maxlen=360) for k in CAMERAS}
        self.elapsed=0.
        self.blinks=0
        self.blink_low={}
        self.descended=set()
        self.started={}
        self.last_pair=None
        self.both_open=False
        self.open_run=0
        self.low_since=None
        self.demo_sound=False
        self.reason=""

    def again(self,reason):
        before=self.name
        self.events.append(("retry",reason,before))
        retained=self.blinks if self.compact and before=="BLINK" and reason not in ("source_generation","broken_continuity") else 0
        if not self.compact and before in ("LEFT","RIGHT"):
            self.misses+=1
            if self.index in (self.first_wink,self.first_wink+4) and self.misses>=2:
                other=self.index+2
                self.sequence[self.index],self.sequence[other]=self.sequence[other],self.sequence[self.index]
                self.misses=0
        if not self.compact and before in ("LEFT","RIGHT") and reason=="inconsistent_side":
            self.conflicts+=1
            if self.conflicts>=2:
                # An incorrect first response must be correctable without losing the other exercises.
                self.index=self.first_wink
                self.sequence=self.initial_sequence.copy()
                self.confirmations=[{},{}]
                self.conflicts=0
        if before=="REOPEN":
            self.index=self.sequence.index("CLOSE_SLOW" if self.compact else "RELAX")
            self.proposed={}
            self.records.pop("closure_pixels",None)
        if before=="OPEN_ONE":
            self.index-=1
            self.pending=None
        self.reset()
        self.blinks=retained
        return "retry"

    def advance(self):
        state="accepted"
        if self.name=="CLOSE_SLOW":
            state="pending_reopen"
        elif self.name=="REOPEN":
            prior=self.records.get(str(self.index-1))
            if prior and prior["status"]=="pending_reopen":prior["status"]="confirmed_by_reopen"
        if self.name in self.intros or self.name=="GAZE":state="instruction"
        if self.name=="WIDEN" and not all(r.get("wide") for r in self.refs.values()):
            state="optional_incomplete"
        self.records[str(self.index)]={"exercise":self.name,"frames":list(self.buffer),"status":state}
        self.events.append((state,self.name,self.index))
        self.index+=1
        self.reset()
        return "next"

    def feed(self,rows,good,dt):
        self.elapsed+=dt
        name=self.name
        if name in self.intros or name in ("HEAD","GAZE"):
            if self.elapsed>=4.4:
                return self.advance()
            return
        if name=="WIDEN" and self.elapsed>=5:
            return self.advance()
        limit=10 if name in self.held else 16
        if self.compact and (name in self.held or name=="RELAX"):
            limit=6
        elif self.compact and name=="BLINK":
            limit=9
        if self.elapsed>limit:
            return self.again(self.reason or "insufficient_evidence")
        if not all(rows.values()):
            self.reason="transport"
            return
        a,b=(rows[k] for k in CAMERAS)
        if abs(a["t"]-b["t"])>MAX_SKEW:
            self.reason="skew"
            return
        if self.last_pair:
            if any(rows[k]["generation"]!=self.last_pair[k]["generation"] or
                   rows[k]["t"]-self.last_pair[k]["t"]>GAP for k in CAMERAS):
                if name in self.held or name in ("OPEN_ONE","REOPEN"):
                    return self.again("broken_continuity")
                self.buffer.clear()
                self.started.clear()
                self.blink_low.clear()
                self.descended.clear()
                self.both_open=False
                self.open_run=0
                self.blinks=0
            elif any(rows[k]["id"]<=self.last_pair[k]["id"] or rows[k]["t"]<=self.last_pair[k]["t"] for k in CAMERAS):
                return
        self.last_pair=rows
        self.buffer.append({k:dict(rows[k],pupil_supported=bool(good[k])) for k in CAMERAS})
        t=min(a["t"],b["t"])
        def window(seconds,minimum):
            result=[r for r in reversed(self.buffer) if t-min(r[k]["t"] for k in CAMERAS)<=seconds+.1]
            if len(result)<minimum or t-min(result[-1][k]["t"] for k in CAMERAS)<seconds:
                return []
            return result
        if name=="RELAX":
            if self.center_samples:
                # Gaze-only warm-up. Never estimate lid bands here. Require a
                # fresh paired center, allowing a blink inside the window.
                def exposed(pair):
                    return all(pair[k].get("iris",0)+pair[k].get("pupil",0)>0 and
                               level(pair[k]["area"],self.refs[k])>=.55 for k in CAMERAS)
                recent=[r for r in self.buffer if t-min(r[k]["t"] for k in CAMERAS)<=1.45]
                if not exposed(recent[-1]) or sum(map(exposed,recent))<self.center_samples:
                    self.reason="await_center_samples"
                    return
                self.reason=""
                self.events.append(("accepted","gaze_center_only",self.index))
                self.records["center"]={"frames":recent,"status":"accepted"}
                self.index=self.sequence.index("GAZE")
                self.reset()
                return "next"
            recent=window(1.35,18)
            if self.compact:
                # A single blink only interrupts the evidence window. A sustained
                # disappearance merits a direct instruction, never a closed reference.
                absent=any(rows[k].get("iris",0)+rows[k].get("pupil",0)==0 for k in CAMERAS)
                if absent:
                    if self.low_since is None:self.low_since=t
                    if t-self.low_since>=.72:return self.again("open_surface_lost")
                else:self.low_since=None
            if self.elapsed<3 or not recent:
                return
            bands={}
            for k in CAMERAS:
                values=[r[k]["area"] for r in recent]
                v=band(values,median(values))
                if (not v["value"] or v["lo"]<.70*v["value"] or
                    sum(r[k].get("iris",0)+r[k].get("pupil",0)>0 for r in recent)<len(recent)/2
                    or sum(v["lo"]<=x<=v["hi"] for x in values)<.72*len(values)
                    or not v["lo"]<=rows[k]["area"]<=v["hi"]):
                    self.reason="unstable_open_"+k
                    return
                v["pupil"]=median(r[k].get("pupil",0) for r in recent)
                bands[k]={"natural":v}
            self.refs=bands
            return self.advance()
        if name in self.requires_open and not self.both_open:
            # All onset evidence must come from this presentation, after reading.
            def open_now(k):
                n=self.refs[k]["natural"]
                ceiling=n["hi"] if name=="WIDEN" else 1.18*n["hi"]
                if name=="SQUINT":return n["lo"]<=rows[k]["area"]<=ceiling
                return max(.72*n["value"],.85*n["lo"])<=rows[k]["area"]<=ceiling
            self.open_run=self.open_run+1 if all(open_now(k) for k in CAMERAS) else 0
            if self.open_run<3:
                self.reason="await_open_pair"
                return
            self.both_open=True
            self.reason=""
        if name=="CLOSE_SLOW":
            recent=list(self.buffer)[-CLOSED_PAIRS:]
            proposal={}
            for k in CAMERAS:
                n=self.refs[k]["natural"]
                area=rows[k]["area"]
                descent=self.descent[k]
                if area>=n["lo"]:
                    descent.clear()
                elif .12*n["value"]<area<n["lo"]:
                    descent.append((rows[k]["id"],area))
                if len(recent)<CLOSED_PAIRS or len(descent)<2:
                    self.reason="await_descent_"+k
                    continue
                values=[r[k]["area"] for r in recent]
                c=band(values,n["value"])
                # At least two intermediate masks before the plateau. An
                # instantaneous dropout held at zero is not a contraction.
                onset=[a for i,a in descent if i<recent[0][k]["id"] and
                       a>c["value"]+.08*n["value"]]
                if len(onset)<2 or (c["value"]<=.05*n["value"] and min(onset)>.60*n["value"]):
                    self.reason="await_descent_"+k
                    continue
                if (c["value"]>=.50*n["value"] or c["hi"]>=n["lo"] or
                    sum(v<.50*n["value"] for v in values)<CLOSED_PAIRS-1 or
                    c["mad_sigma"]>.065*n["value"] or
                    abs(median(values[:len(values)//2])-median(values[len(values)//2:]))>.03*n["value"]
                    or not c["lo"]<=area<=c["hi"]):
                    self.reason="await_low_plateau_"+k
                    continue
                if n.get("pupil",0)>0 and median(r[k].get("pupil",0) for r in recent)>.5*n["pupil"]:
                    self.reason="pupil_still_exposed_"+k
                    continue
                if self.compact:
                    # Select a measured intermediate surface along this
                    # descent. This is not a deliberately held squint.
                    middle=[a for a in onset if c["hi"]<a<n["lo"]]
                    if not middle:
                        self.reason="no_partial_descent_"+k
                        continue
                    c["mid_px"]=min(middle,key=lambda px:abs(px-(n["value"]+c["value"])*.5))
                    c["descent_count"]=len(onset)
                for field in ("pigment","pupil"):
                    component=[r[k].get("pupil",0)+(r[k].get("iris",0) if field=="pigment" else 0)
                               for r in recent]
                    c[field+"_hi"]=band(component,median(component))["hi"]
                proposal[k]=c
            if len(proposal)==2:
                self.records["closure_pixels"]={k:dict(reference_px=self.refs[k]["natural"]["value"],
                    plateau_px=proposal[k]["value"],paired_frames=len(recent),
                    first_id=recent[0][k]["id"],last_id=recent[-1][k]["id"],
                    generation=rows[k]["generation"]) for k in CAMERAS}
                self.reason=""
                self.proposed=proposal
                return self.advance()
            return
        if name in ("REOPEN","OPEN_ONE"):
            # A first pre-presentation frame may have been filtered. Do not
            # report transport loss once current paired masks are arriving.
            self.reason="await_reopening"
            recent=list(self.buffer)[-REOPEN_PAIRS:]
            if len(recent)==REOPEN_PAIRS and all(sum(r[k]["area"]>=self.refs[k]["natural"]["lo"]*.90 and
                                  r[k]["area"]<=self.refs[k]["natural"]["hi"]*1.18
                                  for r in recent)>=len(recent)*.8 and
                                  self.refs[k]["natural"]["lo"]*.90<=rows[k]["area"]<=self.refs[k]["natural"]["hi"]*1.18
                                  for k in CAMERAS):
                if name=="REOPEN":
                    for k in CAMERAS:
                        self.refs[k].update(closed=self.proposed[k],reopened=True)
                        if self.compact:
                            self.refs[k].update(squint=self.proposed[k]["mid_px"],
                                                partial_source="measured_descent")
                else:
                    i,side,k=self.pending
                    proof=self.records["wink_"+str(self.index-1)]
                    if self.compact:
                        if proof["generation"]!=rows[k]["generation"]:
                            return self.again("broken_continuity")
                        proof.update(reopened=True,reopen_id=rows[k]["id"],reopen_generation=rows[k]["generation"])
                        if not valid_wink(proof,side,k,self.refs):
                            return self.again("unconfirmed_wink")
                        self.single_winks[side]=dict(proof)
                    self.confirmations[i][side]=k
                    self.misses=0
                    self.pending=None
                return self.advance()
            return
        levels={k:level(rows[k]["area"],self.refs[k]) for k in CAMERAS}
        if name=="SQUINT":
            recent=window(.40,6)
            if not recent or self.elapsed<1.2:
                return
            mids={}
            for k in CAMERAS:
                values=[r[k]["area"] for r in recent]
                mid=median(values)
                ref=self.refs[k]
                if (not ref["closed"]["hi"]<mid<ref["natural"]["lo"] or
                    not .15<level(mid,ref)<.91 or band(values,mid)["mad_sigma"]>.12*ref["natural"]["value"]):
                    return
                mids[k]=mid
            for k in CAMERAS:
                self.refs[k]["squint"]=mids[k]
            return self.advance()
        if name=="BLINK":
            if all(v>=.66 for v in levels.values()):
                if len(self.blink_low)==2 and t-min(self.blink_low.values())<.85 and abs(
                        self.blink_low["eye1"]-self.blink_low["eye2"])<.17:
                    self.blinks+=1
                self.blink_low.clear()
                self.started={k:t for k in CAMERAS}
                self.descended.clear()
            elif self.started:
                for k in CAMERAS:
                    if levels[k]<=.4 and (rows[k]["area"]>0 or k in self.descended):
                        self.blink_low.setdefault(k,t)
                    elif .4<levels[k]<.8:
                        self.descended.add(k)
            if self.blinks>=2:
                for r in self.refs.values():
                    r["blink_count"]=self.blinks
                return self.advance()
        if name in ("LEFT","RIGHT"):
            i=int(self.index>=self.first_wink+4)
            side=name.lower()
            recent=list(self.buffer)[-10:] if len(self.buffer)>=10 else []
            for k in CAMERAS:
                peer=CAMERAS[1] if k==CAMERAS[0] else CAMERAS[0]
                if levels[k]>=.78:
                    self.started.pop(k,None)
                if 0<levels[k]<.76 or (levels[k]==0 and rows[k]["area"]>0):
                    self.started[k]=True
                if (not recent or k not in self.started
                        or levels[k]>.26):
                    continue
                exclusive=sum(level(r[k]["area"],self.refs[k])<=.28 and
                              level(r[peer]["area"],self.refs[peer])>=.53 for r in recent)
                if exclusive<.75*len(recent) or levels[peer]<.53:
                    # A voluntary wink can also narrow the other eye. Require an
                    # independently resolved iris/pupil surface above the entire
                    # residual band, and separation from the other camera.
                    if not self.both_open or not partial_witness(window(.5,8),k,peer,self.refs):
                        if self.reason!="inconsistent_side":
                            self.reason="both_low_or_ambiguous"
                        continue
                if k in self.confirmations[i].values() or (i and self.confirmations[0][side]!=k):
                    self.reason="inconsistent_side"
                    continue
                proof="open_peer" if exclusive>=.75*len(recent) and levels[peer]>=.53 else "partial_peer"
                if proof=="partial_peer":
                    b=self.refs[peer]["closed"]
                    required=max(self.refs[peer]["squint"],b["hi"]+max(b["mad_sigma"],(b["hi"]-b["value"])/3))
                    if median(r[peer]["area"] for r in window(.5,8))<required:
                        proof="paired_semantic_pupil"
                self.records["wink_"+str(self.index)]=dict(camera=k,side=side,evidence=proof)
                if self.compact:
                    samples=recent if proof=="open_peer" else list(reversed(window(.5,8)))
                    fields=("id","t","generation","area","iris","pupil","pupil_supported")
                    snapshot=[{source:{f:pair[source][f] for f in fields if f in pair[source]}
                               for source in CAMERAS} for pair in samples]
                    self.records["wink_"+str(self.index)].update(
                        window=snapshot,
                        pairs=len(recent),open_pairs=self.open_run,first=recent[0][k]["id"],last=rows[k]["id"],
                        low_max=max(level(r[k]["area"],self.refs[k]) for r in recent),
                        peer_min=min(level(r[peer]["area"],self.refs[peer]) for r in recent),
                        generation=rows[k]["generation"],reopened=False)
                self.pending=(i,side,k)
                self.reason=""
                return self.advance()
        if name=="WIDEN":
            recent=window(.5,7)
            if recent and self.elapsed>1.5:
                for k in CAMERAS:
                    n=self.refs[k]["natural"]
                    values=[r[k]["area"] for r in recent]
                    if (median(values)>n["hi"]+.03*n["value"] and
                        band(values,n["value"])["mad_sigma"]<.08*n["value"] and
                        sum(r[k].get("iris",0)+r[k].get("pupil",0)>0 for r in recent)>=3):
                        self.refs[k]["wide"]=median(values)
                if all(r.get("wide") for r in self.refs.values()):
                    return self.advance()

