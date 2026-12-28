"""One authenticated loopback client per Unity child. All calibration decisions remain in Trinity."""
import json
from pathlib import Path
import secrets
import time
from collections import Counter, deque

import numpy as np
from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal
from PySide6.QtNetwork import QHostAddress, QTcpServer

from .ocular_calibration import CAMERAS, MAX_SKEW, MAX_AGE, MIN_FRAMES, display_edge
from . import lid_profiles
from .eye_dynamics import Exercises, level
from .head_range import HeadRange, in_range, motion, pose_motion, pose_at
from .dot_range import DotRange, POSITIONS
from .vr_words import words
from .semantic_pupil import SemanticGate
from .classic_roi import ClassicGate
from .vr_trace import SessionTrace
from .ocular_runtime import OcularRuntime
from .vr_calibration import VRCalibration, local_direction, vector, vr_profile_ok

ROOT=Path(__file__).resolve().parents[2]


def demo_boundary(profile, observation, gaze, lids, now):
    """Unscored direction cue for fresh, open, same-frame Classic observations."""
    if not observation or observation.get("gaze") is not None:
        return None
    edges=[]
    for eye in observation["eyes"].values():
        k=eye["camera"]
        row,lid=gaze.get(k),lids.get(k)
        if (k not in profile["models"] or eye.get("closed") is not False
                or (eye.get("raw_openness") or 0)<.35 or not row or not lid
                or row["kind"]!="classic_pupil" or not row["valid"] or not .15<=row["q"]<=1
                or row["generation"]!=lid["generation"] or lid["id"]!=row["id"]
                or not 0<=now-row["t"]<=MAX_AGE or not 0<=now-lid["t"]<=MAX_AGE
                or abs(row["t"]-lid["t"])>MAX_SKEW or lid.get("pupil",0)<=0):
            continue
        pt=display_edge(profile["models"][k],row)
        if pt is not None:edges.append((row["q"],pt))
    if len(edges)==2 and np.linalg.norm(np.subtract(edges[0][1],edges[1][1]))>.6:
        return None
    return max(edges,key=lambda r:r[0])[1] if edges else None


class Trial:
    def __init__(self, eyes, identity, commit, *, classic=False, compact=False,
                 scope="full", lid_record=None, save_lids=None):
        if scope not in ("full","gaze","lids") or (scope!="full" and not (classic and compact)):
            raise ValueError("unsupported calibration scope")
        if scope=="gaze" and not lid_profiles.valid(lid_record):
            raise ValueError("missing eyelid references")
        if scope=="lids" and not callable(save_lids):
            raise ValueError("missing eyelid storage")
        self.scope=scope
        self.lid_record=lid_record
        self.save_lids=save_lids
        self.eyes, self.identity, self.commit = eyes, identity, commit
        self.gate_type=ClassicGate if classic else SemanticGate
        self.model=VRCalibration(classic=classic)
        self.runtime=OcularRuntime()
        self.bound=None
        self.auto=None
        self.seq=1
        self.mode="prepare"
        self.since=None
        self.stage_start=None
        self.poses=deque(maxlen=90)
        self.seen={}
        self.records={}
        self.collected={k:[] for k in CAMERAS}
        self.problem=""
        self.candidate=None
        self.finish_held=False
        self.outcome=""
        self.clock_reason=""
        self.clock_gap=None
        self.last_pose=0.
        self.orientation={}
        self.eye_status={}
        self.gates = {k: self.gate_type() for k in CAMERAS}
        self.issue_since = None
        self.attempt = None
        self.actions = {}
        self.generations = None
        self.copy=words("es")
        self.compact=compact
        self.exercise=Exercises(compact)
        if scope=="gaze":
            from .classic_auto import OPEN_SAMPLES
            lid_profiles.restore(self.exercise,lid_record)
            self.exercise.index=0
            self.exercise.center_samples=OPEN_SAMPLES
        self.message=""
        self.remaining=0.
        self.last_tick=None
        self.sound=""
        self.sound_id=0
        self.audio_events=deque(maxlen=48)
        self.recenter=False
        self.open_since=None
        self.sound_time=0.
        self.deadline=None
        self.actions_stage="prepare"
        self.save_failed=False
        self.spatial_elapsed=0.
        self.point_misses=0
        self.reacquire={k:deque(maxlen=32) for k in CAMERAS}
        self.rejections={k:Counter() for k in CAMERAS}
        self.suspended=False
        self.sweep=DotRange() if compact else HeadRange()
        self.hidden_since=None
        self.front_revision=None
        self.visible_since=None
        self.green_since=None
        self.visible_seq=None
        self.display_block=""
        self.failed_reads=0
        self.retry_open=False
        self.demo_missing=None
        self.demo_seen=False
        self.saved_at=None
        self.check_audio=False
        self.hidden_count=0

    def reset_point(self):
        self.seq+=1
        self.poses.clear()
        self.spatial_elapsed=0.
        self.model.restart_step()
        self.collected={k:[] for k in CAMERAS}
        for k in CAMERAS:
            self.rejections[k].clear()
            self.reacquire[k].clear()
        self.stage_start=None

    def presented_target(self):
        # Only a failed training ray can move inward along the same meridian.
        # Holdouts and distances never change. Labels always come from Unity.
        step=self.model.step
        scales=(1.,.82,.68,.68) if self.compact else (1.,1.,.82,.68)
        scale=scales[min(self.point_misses,3)] if step.kind=="fit" else 1.
        limits=(self.model.head_range or {}).get("limits")
        return tuple(v*scale for v in in_range(step.target,limits))

    def recovery_ready(self,gaze,lids,t):
        # These frames prove reacquisition only. Never train on the text.
        for k in self.model.pending:
            row,lid=gaze[k],lids[k]
            recent=self.reacquire[k]
            while recent and t-recent[0]>.55:
                recent.popleft()
            if (row and row["valid"] and row["q"]>=.15 and lid
                    and row["id"]==lid["id"] and abs(lid["t"]-row["t"])<=MAX_SKEW
                    and k in self.model.refs and level(lid["area"],self.model.refs[k])>=.35
                    and (not recent or row["t"]>recent[-1])):
                recent.append(row["t"])
        enough=any if self.model.flex else all
        return enough(len(self.reacquire[k])>=MIN_FRAMES and t-self.reacquire[k][-1]<=.12
                      for k in self.model.pending)

    def resume_spatial(self):
        self.suspended=False
        self.point_misses=0
        self.model.repairs.clear()
        self.reset_point()
        self.next_screen("FACE_FRONT" if self.compact else "RELAX",3.)

    @property
    def activity(self):
        if self.message: return self.message
        if self.recenter and self.mode=="exercise": return "RELAX"
        if self.mode=="sweep": return self.sweep.name
        if self.mode=="step": return self.model.step.kind
        if self.mode=="exercise": return self.exercise.name
        return self.mode

    def needs_orb(self):
        if self.message:
            return not self.compact and self.mode=="step" and self.message in ("RELAX","LOST_TRACKING")
        if self.mode=="exercise":
            return self.activity not in (*self.exercise.intros,"GAZE")
        return self.mode in ("sweep","step")

    def cue(self, **extra):
        s=self.model.step if self.mode=="step" and not self.message else None
        x,y=self.presented_target() if s else (0.,0.)
        text=self.copy.get(self.activity,"")
        if self.mode=="sweep" and self.activity in self.sweep.instructions:
            text=self.copy["TURN_OTHER"]
        measure=self.needs_orb()
        align=self.activity=="FIX_POINT" and not self.message
        read=(4.1 if align else 3.3) if measure and text else 0.
        if self.mode=="sweep" and measure and text and not align:
            read=2.1 if self.activity=="RETURN_CENTER" else 2.8
        if self.compact:
            align=self.activity=="RELAX" and self.mode=="exercise" and not self.recenter and not self.message
            if self.mode=="sweep" and not self.message:
                x,y=POSITIONS[self.sweep.name]
                text=""
                read=0.
            elif self.mode=="exercise" and not self.message:
                text=self.copy.get("SHORT_"+self.activity,text)
                if self.activity=="BLINK" and self.exercise.blinks==1:
                    text=self.copy["BLINK_ONE"]
                if self.activity=="RELAX" and self.retry_open:
                    text=self.copy["OPEN_FIRST"]
                if self.recenter or self.activity in ("REOPEN","OPEN_ONE"):
                    text=""
                    read=0.
                elif measure:
                    read=5.0 if self.activity in self.exercise.held else 4.5
        wait_open=(self.mode=="exercise" and self.activity in self.exercise.requires_open
                   and not self.exercise.both_open)
        return dict(mode=self.mode,seq=self.seq,text=text,problem=self.problem,
                    waitOpen=wait_open,direct=self.compact,
                    retryInput=self.message=="RETRY_FIT" or self.check_audio,
                    align=align,alignHelp=self.copy["ALIGN"],readSeconds=read,
                    cancel=self.copy["CANCEL"],cancelTrigger=self.copy["CANCEL_TRIGGER"],
                    exitLabel=self.copy["EXIT"],waitLink=self.copy["WAIT_LINK"],
                    soundId=self.sound_id,sound=self.sound,
                    closing=self.activity in self.exercise.held and not (self.compact and wait_open),
                    eye1=self.eye_status.get("eye1"),eye2=self.eye_status.get("eye2"),
                    meters=self.model.meters if s else (1.5 if measure and not (self.compact and wait_open) else 0.),
                    x=x,y=y,**extra)

    def tone(self,sound,reason,now):
        self.sound_id+=1
        self.sound=sound
        self.sound_time=now
        self.audio_events.append(dict(action="request",number=self.sound_id,sound=sound,reason=reason))

    def next_screen(self,message="",seconds=0.):
        self.hidden_since=None
        self.green_since=None
        self.message=message
        self.remaining=seconds
        self.seq+=1
        self.deadline=None
        self.visible_since=None
        self.last_tick=None
        self.problem=""

    def direct_retry(self,name,reason,now):
        # Only the failed exercise is reset. Never acknowledge a closure on timeout.
        self.failed_reads+=1
        if name in self.exercise.held:
            self.tone("retry",reason,now)
        if name=="RELAX":
            self.retry_open=True
            if self.auto:
                for eye in self.auto.eyes.values(): eye.open.clear()
        if name in (*self.exercise.held,"REOPEN","OPEN_ONE"):
            # A second solid dot before the repeated instruction looked like
            # permission to close. The same open-pair check runs on the retry.
            self.recenter=False
            self.open_since=None
        if self.failed_reads>=2:
            self.next_screen("RETRY_FIT")
        elif name in ("RELAX","BLINK"):
            self.next_screen()
        else:
            key={"LEFT":"RETRY_LEFT","RIGHT":"RETRY_RIGHT"}.get(self.exercise.name,"RETRY_CLOSE")
            self.next_screen(key,3.5)

    def retry_closed(self,reason,now):
        if self.compact:
            name=self.exercise.name
            self.attempt=dict(index=self.exercise.index,stage=name,passed=False,criterion=reason)
            self.exercise.again(reason)
            self.direct_retry(name,reason,now)
            return
        if self.exercise.name in ("LEFT","RIGHT"):
            self.recenter=True
            self.open_since=None
        self.exercise.again(reason)
        self.tone("retry",reason,now)
        self.next_screen("RETRY",2.5)

    def collect(self,rows,now,dt):
        ex=self.exercise
        name=ex.name
        if name in ("AUDIO_OK","AUDIO_RETRY") and not ex.demo_sound and ex.elapsed>=.9:
            ex.demo_sound=True
            self.tone("ok" if name=="AUDIO_OK" else "retry","preview",now)
        index=ex.index
        result=ex.feed(rows,{k:self.eye_status[k]["gaze"] for k in CAMERAS},dt)
        self.actions_stage=name
        for k in CAMERAS:
            self.actions[k]=ex.reason or "collect"
        if not result:
            return self.cue()
        self.attempt=dict(index=index,stage=name,passed=result=="next",criterion=ex.events[-1][1],
                          references={k:dict(r) for k,r in ex.refs.items()},
                          confirmations=[dict(r) for r in ex.confirmations],
                          proposal=ex.records.get("wink_"+str(index)) if result=="next" else None)
        if name=="CLOSE_SLOW" and result=="next":
            self.attempt["pixel_evidence"]=ex.records["closure_pixels"]
            self.attempt["passed"]=False
            self.attempt["pending_reopen"]=True
            self.attempt["criterion"]="bilateral_pixel_plateau_pending_reopen"
        if name=="REOPEN" and result=="next":
            self.attempt["pixel_evidence"]=ex.records.get("closure_pixels")
            self.attempt["criterion"]="bilateral_pixel_closure_confirmed"
        if name=="WIDEN" and result=="next":
            self.attempt["optional"]=True
            self.attempt["measured"]=[k for k in CAMERAS if "wide" in ex.refs[k]]
            self.attempt["passed"]=len(self.attempt["measured"])==2
            if not self.attempt["passed"]:self.attempt["criterion"]="optional_unmeasured"
        if name in ex.intros or name=="GAZE":
            self.attempt["criterion"]="instruction_only"
            self.attempt["measurement"]=False
        if self.compact:
            if result=="retry":
                self.direct_retry(name,ex.events[-1][1],now)
                return self.cue()
            if self.scope=="lids" and name=="OPEN_ONE" and ex.name=="GAZE":
                record=lid_profiles.from_exercises(ex)
                if not record or self.identity()!=self.bound:
                    return self.exit("Perfil de párpados incompleto.")
                if not self.save_lids(record):
                    return self.exit("No se pudo guardar el perfil de párpados.")
                self.saved_at=now
                self.mode="saved"
                self.outcome="Perfil de párpados validado y guardado."
                self.next_screen("SUCCESS")
                return self.cue()
            if self.scope=="gaze" and name=="RELAX":
                # RELAX only locates the Classic ROI. Never overwrite stored lid bands.
                self.attempt["criterion"]="gaze_center_only"
                self.attempt["references"]=ex.refs
                self.next_screen()
                return self.cue()
            if name in ex.held:
                if name in ("LEFT","RIGHT"):
                    self.attempt.update(passed=False,pending_reopen=True,criterion="wink_pending_reopen")
                self.tone("ok",name+" pixel_evidence",now)
                self.next_screen()
                return self.cue()
            if name in ("RELAX","REOPEN","BLINK","OPEN_ONE"):
                self.failed_reads=0
                self.retry_open=False
                self.next_screen("SUCCESS",.55)
                return self.cue()
        if name in ex.held:
            self.tone("ok" if result=="next" else "retry",name+" "+str(ex.events[-1][1]),now)
        if result=="retry":
            if name in ("LEFT","RIGHT","OPEN_ONE"):
                self.recenter=True
                self.open_since=None
            self.next_screen("RETRY",2.5)
        elif self.compact and name=="GAZE":
            self.model.take_exercises(ex)
            if self.scope=="gaze" and not ex.single_winks:
                self.model.gestures.extend(["left","right"])
            self.records["exercises"]=ex.records
            self.mode="sweep"
            self.sweep=DotRange()
            self.next_screen()
        elif name=="AUDIO_RETRY":
            self.next_screen("WAIT_DOT",4.4)
        elif name=="HEAD":
            self.mode="sweep"
            self.sweep=HeadRange()
            self.next_screen()
        elif not ex.name:
            self.model.take_exercises(ex)
            self.records["exercises"]=ex.records
            self.mode="step"
            self.next_screen()
        elif name=="OPEN_ONE":
            self.next_screen("SUCCESS",.55)
        else:
            self.next_screen()
        return self.cue()

    def configure_auto(self,stage,raw):
        # Internal crop/threshold changes are permitted only at these boundaries.
        # User edits, source swaps and stale frames must not rebind a profile.
        before=self.identity()
        if (not before or before!=self.generations or not self.bound or
                before[0]!=self.bound[0] or not self.auto.finish(stage,self.exercise.refs,raw)):
            return False
        current=self.identity()
        if not current or current[1:]!=before[1:]:
            return False
        self.bound=self.generations=current
        self.gates={k:self.gate_type() for k in CAMERAS}
        self.records["classic_auto"]=self.auto.report()
        if self.attempt is not None:
            self.attempt["classic_auto"]=self.records["classic_auto"]
        return True

    def exit(self, msg):
        self.problem=""
        self.outcome=msg
        self.mode="exit"
        self.candidate=None
        return self.cue()

    def tick(self,f,now):
        cmd=f.get("command","")
        if self.mode=="exit": return self.cue()
        if self.mode=="saved":
            if now-self.saved_at>=1.1:return self.exit(self.outcome)
            return self.cue()
        if cmd=="cancel": return self.exit("Calibración VR cancelada.")
        if self.suspended:
            return dict(self.cue(),mode="exit")
        if cmd=="xr_failed": return self.exit("OpenXR no presentó imagen estereoscópica. Comprueba Link o SteamVR.")
        if self.sound and f.get("audioAck")==self.sound_id:
            self.audio_events.append(dict(action="player_ack",number=self.sound_id,sound=self.sound))
            self.sound=""
        if self.sound and now-self.sound_time>2.0:
            self.audio_events.append(dict(action="missing_ack",number=self.sound_id,sound=self.sound))
            self.sound=""
            if self.mode=="exercise":
                if self.exercise.name in ("OPEN_ONE","REOPEN"):
                    self.exercise.again("missing_audio_ack")
                self.exercise.demo_sound=False
                if self.compact:
                    self.check_audio=True
                    self.recenter=True
                    self.next_screen("CHECK_AUDIO")
                else:self.next_screen("RETRY",2.5)
        key=self.identity()
        if self.bound and key and self.bound[0]!=key[0]:
            return self.exit("Cambió el dispositivo o la orientación ocular. Sesión VR descartada.")
        if key and self.generations is not None and key != self.generations:
            self.reset_point()
            if self.mode=="sweep":
                self.sweep.interrupt()
            if self.mode=="exercise":
                if self.activity in self.exercise.held:
                    self.retry_closed("source_generation",now)
                elif self.exercise.name in ("REOPEN","OPEN_ONE"):
                    before=self.exercise.name
                    self.exercise.again("source_generation")
                    if self.compact:self.direct_retry(before,"source_generation",now)
                    else:self.next_screen("RETRY",2.5)
                else:
                    self.exercise.reset()
            self.seen.clear()
            self.since=None
        if key: self.generations=key
        raw=self.eyes()
        gaze,lids={},{}
        self.actions={}
        for k in CAMERAS:
            report, gaze[k], lids[k], transport=self.gates[k].observe(raw.get(k),now,self.exercise.refs.get(k),areas=True,
                    verify_pixels=self.mode=="exercise" and not self.message and self.needs_orb())
            self.eye_status[k]=report
            if transport:
                self.orientation[k]=raw[k]["rotation_clockwise"]
        t=f["t"]
        clock_ok=(0<=f["uncertainty"]<=.018 and -.008<=now-t<=.12 and t>self.last_pose)
        self.clock_reason=("incertidumbre de reloj" if not 0<=f["uncertainty"]<=.018 else
                           "pose futura" if now-t<-.008 else "pose antigua" if now-t>.12 else
                           "pose repetida o fuera de orden" if t<=self.last_pose else "")
        if clock_ok:
            self.last_pose=t
            self.clock_gap=None
        elif self.clock_gap is None:
            self.clock_gap=now
        ipd=float(np.linalg.norm(vector(f["left"])-vector(f["right"])))
        spatial_ok=(.035<ipd<.10 and abs(np.linalg.norm(vector(f["rotation"],"xyzw"))-1)<.015)
        issue=""
        if not (f["stereo"] and spatial_ok and f["focused"] and f["tracked"] and clock_ok):
            issue="XR_FOCUS"
        elif not f["controllers"] and (not self.compact or self.mode in ("prepare","demo")
                                      or self.message=="RETRY_FIT" or self.check_audio):
            issue="WAIT_CONTROLLER"
        elif not f.get("audioReady",False):
            if self.compact:self.check_audio=True
            issue="CHECK_AUDIO" if self.compact else "FAILED"
        elif self.check_audio:
            if f.get("retrySeq")==self.seq==f["seq"]:
                self.check_audio=False
                self.next_screen()
                return self.cue()
            issue="CHECK_AUDIO"
        elif not key:
            issue="WAIT_CAMERA"
        elif self.mode=="prepare":
            if not all(lids.values()):
                issue="WAIT_CAMERA"
            elif self.scope=="lids":
                if not all(r["iris"]+r["pupil"]>0 for r in lids.values()):
                    issue="LOST_TRACKING"
            elif self.gate_type is ClassicGate:
                # Bootstrapping the ROI must not require a working manual ROI.
                ready=any(gaze[k] and gaze[k]["valid"] for k in CAMERAS)
                if self.auto:
                    ready=ready or any(lids[k]["iris"]+lids[k]["pupil"]>0 for k in self.auto.eyes)
                if not all(lids[k]["area"]>0 for k in CAMERAS) or not ready:
                    issue="LOST_TRACKING"
            elif not all(lids[k]["iris"]+lids[k]["pupil"]>0 for k in CAMERAS):
                issue="LOST_TRACKING"
        elif ((self.mode=="step" and not self.message) or self.activity=="HEAD" or
              (self.compact and self.mode=="sweep" and not self.message)) and not f["stable"]:
            issue="WAIT_STABLE"
        if self.mode=="demo":
            if not cmd: self.finish_held=False
            if (cmd=="finish" and not self.finish_held and not issue
                    and (not self.compact or self.demo_seen and f["seq"]==self.seq)
                    and vr_profile_ok(self.candidate)):
                self.finish_held=True
                if self.commit(self.candidate,self.records):
                    if self.compact:
                        self.mode="saved"
                        self.saved_at=now
                        self.outcome="Perfil VR validado y guardado."
                        self.next_screen("SUCCESS")
                        return self.cue()
                    return self.exit("Perfil VR validado y guardado.")
                self.save_failed=True
            self.problem=self.copy.get(issue or ("SAVE_FAILED" if self.save_failed else ""),"")
            obs=self.runtime.update_hybrid(self.candidate,gaze,lids,now) if not issue else None
            g=obs and obs["gaze"]
            edge=demo_boundary(self.candidate,obs,gaze,lids,now) if self.compact and not g else None
            self.display_block=issue or ("live" if g else "boundary" if edge else "no_measurement")
            if self.compact and not self.problem:
                if g:
                    self.demo_seen=True
                    self.demo_missing=None
                elif edge:self.demo_missing=None
                elif self.demo_missing is None:self.demo_missing=now
                elif now-self.demo_missing>.55:self.problem=self.copy["DEMO_LOST"]
            return self.cue(gaze=bool(g),gx=g[0] if g else 0.,gy=g[1] if g else 0.,
                            edgeOnly=bool(edge),edgeX=edge[0] if edge else 0.,edgeY=edge[1] if edge else 0.)
        if self.mode=="exercise" and not self.message and self.exercise.name not in self.exercise.held:
            if self.exercise.name in ("RELAX","SQUINT","BLINK","REOPEN","OPEN_ONE") and not all(lids.values()):
                issue=issue or "WAIT_CAMERA"
        preparing=self.compact and self.mode=="exercise" and self.activity in self.exercise.held and not self.exercise.both_open
        if self.compact and self.activity in self.exercise.held and not preparing:
            # Start only when Unity reports the unobstructed, drawn point.
            if (self.deadline is None and f["seq"]==self.seq and f.get("orbVisible")
                    and f.get("rendered") and f.get("targetDrawn") and f.get("targetInView")
                    and not f.get("textVisible",True)):
                self.deadline=now+6.
            if self.deadline is not None:
                failure="safety_timeout" if now>=self.deadline else ""
                if not all(lids.values()):failure="lost_surface"
                if not f["focused"] or not f["tracked"] or not f["stereo"]:failure="XR_FOCUS"
                if failure:
                    self.retry_closed(failure,now)
                    return self.cue()
        elif not self.compact and self.activity in self.exercise.held:
            # Safety watchdog only. It cannot award a sample, even with focus.
            if self.deadline is None:
                self.deadline=now+(12 if f.get("orbVisible") and not f.get("textVisible",True) else 15)
            if now>=self.deadline:
                self.retry_closed("safety_timeout",now)
                return self.cue()
        if issue:
            self.visible_since=None
            self.green_since=None
            self.open_since=None
            for recent in self.reacquire.values():
                recent.clear()
            if self.mode=="sweep" and self.poses:
                self.poses.clear()
                self.sweep.interrupt()
                self.seq+=1
            self.since=self.last_tick=None
            if self.issue_since is None: self.issue_since=now
            if self.mode=="step" and (self.poses or self.stage_start is not None):
                self.reset_point()
            if (self.mode=="prepare" and issue!="LOST_TRACKING") or now-self.issue_since>.42:
                self.problem=self.copy[issue]
                if self.activity in self.exercise.held and (not self.compact or self.deadline is not None):
                    self.retry_closed(issue,now)
            return self.cue()
        self.issue_since=None
        self.problem=""
        if self.mode=="prepare":
            if self.since is None: self.since=now
            if now-self.since>=.65:
                self.bound=key
                self.mode="exercise"
                self.next_screen()
            return self.cue()
        # The white target must be drawn and visible. Readiness is independent
        # of colour and is checked again at the pose timestamp.
        shown=f.get("orbVisible") and (not self.compact or (f.get("targetInView") and f.get("targetDrawn")))
        # R10 checked both eyes before releasing the action cue. In the new
        # guide the cue is the appearance of the white dot.
        # At zero distance Unity shows an outline, not the scored sphere.
        # Only run the existing opening check. No unseen frames can train a gesture.
        if preparing:
            if f["seq"]!=self.seq:
                self.display_block="old_sequence"
                return self.cue()
            if not f["settled"] or not f.get("rendered") or f.get("textVisible",True):
                self.visible_since=self.last_tick=None
                if self.exercise.last_pair is not None:self.exercise.reset()
                self.display_block="text_or_help" if f.get("textVisible") else "transition"
                return self.cue()
            self.display_block="await_open_pair"
            if self.visible_since is None:self.visible_since=t
            dt=min(.09,max(0.,t-self.last_tick)) if self.last_tick else 0.
            self.last_tick=t
            current={k:r if r and r["t"]>=self.visible_since else None for k,r in lids.items()}
            out=self.collect(current,now,dt)
            if self.exercise.both_open:
                self.exercise.buffer.clear()
                self.exercise.elapsed=0.
                self.visible_since=self.last_tick=None
                self.display_block="await_dot"
            return out
        if self.compact and self.needs_orb() and f["seq"]==self.seq:
            if self.activity=="RELAX" and f.get("frontRevision")!=self.front_revision:
                self.front_revision=f.get("frontRevision")
                self.visible_since=self.last_tick=None
                if not self.recenter and self.mode=="exercise":
                    self.exercise.reset()
                    if self.auto:
                        for eye in self.auto.eyes.values():eye.open.clear()
            # A target behind the player or a culled sphere cannot score.
            # Deliberate holds have their own audible safety deadline.
            if not f.get("textVisible",True) and not shown:
                if self.hidden_since is None:self.hidden_since=now
                if now-self.hidden_since>1.2:
                    if self.activity in self.exercise.held:
                        self.retry_closed("target_not_visible",now)
                    else:
                        if self.mode=="step":self.reset_point()
                        if self.mode=="sweep":self.sweep.interrupt()
                        if self.mode=="exercise" and not self.recenter:self.exercise.reset()
                        self.hidden_count+=1
                        self.next_screen("RETRY_FIT" if self.hidden_count>=2 else "FACE_FRONT",2.7)
                    return self.cue()
            else:
                self.hidden_since=None
                if shown and f["settled"]:self.hidden_count=0
        target_unready=(self.mode in ("sweep","step") and self.needs_orb()
                      and not f.get("actionReady",True))
        if target_unready or f["seq"]!=self.seq or not f["settled"] or (self.needs_orb() and
                (not f.get("rendered") or not shown or f.get("textVisible",True))):
            self.display_block=("old_sequence" if f["seq"]!=self.seq else
                                "text_or_help" if f.get("textVisible") else
                                "orb_hidden" if not shown else
                                ("await_fixation" if self.compact else "await_green") if target_unready and f["settled"] else "transition")
            self.visible_since=None
            self.green_since=None
            self.poses.clear()
            self.last_tick=None
            return self.cue()
        self.display_block=""
        if self.needs_orb():
            if self.visible_seq!=self.seq or self.visible_since is None:
                self.visible_seq=self.seq
                self.visible_since=t
                self.last_tick=None
            # A fresh IPC envelope can still contain camera frames captured
            # before the last text/transition disappeared.
            for k in CAMERAS:
                if lids[k] and lids[k]["t"]<self.visible_since:lids[k]=None
                if gaze[k] and gaze[k]["t"]<self.visible_since:gaze[k]=None
        dt=min(.09,max(0.,t-self.last_tick)) if self.last_tick else 0.
        self.last_tick=t
        if self.message:
            if self.message=="RETRY_FIT":
                if f.get("retrySeq")==self.seq:
                    self.failed_reads=0
                    self.hidden_count=0
                    self.point_misses=0
                    if self.mode=="step":
                        self.model.repairs.clear()
                        self.model.repair_limit=False
                        self.reset_point()
                    if self.mode=="sweep":
                        self.sweep.resume_missing()
                    self.next_screen()
                return self.cue()
            self.remaining-=dt
            if not self.compact and self.mode=="step" and self.message in ("RELAX","LOST_TRACKING"):
                ready=self.recovery_ready(gaze,lids,t)
                if self.remaining<=0 and ready:
                    self.next_screen()
                elif self.remaining<=0 and self.message=="RELAX":
                    self.next_screen("LOST_TRACKING",1.)
                elif self.remaining<=-12:
                    self.next_screen("FAILED",4.)
                return self.cue()
            if self.remaining<=0:
                if self.mode in ("step","sweep") and self.message=="FAILED":
                    self.suspended=True
                    return dict(self.cue(),mode="exit")
                if self.message=="SUCCESS" and self.mode=="complete":
                    self.next_screen("COMPLETE",2.7)
                elif self.message=="COMPLETE":
                    self.next_screen("FREE_GAZE",4.1)
                else:
                    if self.message=="FREE_GAZE":
                        self.mode="demo"
                    self.next_screen()
            return self.cue()
        if self.mode=="sweep":
            if not self.compact and self.sweep.name=="FIX_POINT" and self.sweep.revision!=f.get("frontRevision",0):
                self.poses.clear()
                if self.auto:
                    for eye in self.auto.eyes.values():
                        eye.groups.clear()
                self.sweep=HeadRange()
                self.sweep.revision=f["frontRevision"]
                dt=0.
            f["derived"]=pose_motion(self.poses[-1] if self.poses else None,f)
            self.poses.append(f)
            self.actions_stage=self.sweep.name
            if self.auto and f["angular"]<=85 and f["linear"]<=.65:
                self.auto.observe(self.sweep.name,raw,lids,self.exercise.refs)
            result=self.sweep.feed(f,self.poses,gaze,lids,self.exercise.refs,
                                   self.exercise.confirmations[0],local_direction,dt)
            if result:
                self.attempt=self.sweep.last_result
                self.poses.clear()
                if self.auto:
                    if result=="next" and "observed" in self.attempt:
                        for eye in self.auto.eyes.values():
                            eye.finish_turn(self.actions_stage,self.attempt["observed"])
                    if self.compact and result=="retry" and self.actions_stage=="FIX_POINT":
                        if not self.configure_auto("FIX_POINT",raw):
                            return self.exit("Configuración ocular incompatible.")
                    if result in ("retry","suspend"):
                        for eye in self.auto.eyes.values():eye.groups.pop(self.actions_stage,None)
                    elif result=="done" or self.actions_stage=="FIX_POINT":
                        if not self.configure_auto("done" if result=="done" else "FIX_POINT",raw):
                            return self.exit("Configuración ocular incompatible.")
                if result=="done":
                    self.model.head_range=self.sweep.report
                    self.records["head_range"]=self.sweep.records
                    self.mode="step" if self.compact else "exercise"
                    self.next_screen()
                elif result=="suspend":
                    self.next_screen("RETRY_FIT" if self.compact else "FAILED",4.)
                elif result=="retry":
                    self.next_screen("FACE_FRONT" if self.compact else "RETRY",2.5)
                else:
                    self.next_screen()
            return self.cue()
        if self.mode=="exercise":
            if self.recenter:
                refs=self.exercise.refs
                if self.compact and self.visible_since is not None and t-self.visible_since>4.:
                    self.open_since=None
                    self.failed_reads+=1
                    self.next_screen("RETRY_FIT" if self.failed_reads>=2 else "OPEN_FIRST",2.5)
                    return self.cue()
                # R9/R10 re-centering used the personal partial reference.
                # Before the bilateral closure is learned only natural is available.
                if not all(lids[k] and lids[k]["area"]>refs[k].get("squint",.90*refs[k]["natural"]["lo"])
                           for k in CAMERAS):
                    self.open_since=None
                elif self.open_since is None:
                    self.open_since=t
                elif t-self.open_since>=.6:
                    self.recenter=False
                    self.next_screen()
                return self.cue()
            if self.sound and self.exercise.name in ("REOPEN","OPEN_ONE"):
                return self.cue()
            # White collects the initial open pair only. Wait for the rendered
            # green cue, then ignore any camera frame from before that cue.
            if not self.compact and self.exercise.name in self.exercise.requires_open and "actionReady" in f:
                if not self.exercise.both_open:
                    self.green_since=None
                elif not f["actionReady"]:
                    self.display_block="await_green"
                    self.green_since=None
                    return self.cue()
                else:
                    if self.green_since is None:
                        self.green_since=t
                    if any(row and row["t"]<self.green_since for row in lids.values()):
                        self.display_block="before_green"
                        return self.cue()
            if self.auto and self.exercise.name=="RELAX":
                if all(lids.values()) and abs(lids["eye1"]["t"]-lids["eye2"]["t"])<=MAX_SKEW:
                    self.auto.observe("RELAX",raw,lids,self.exercise.refs)
                cue=self.collect(lids,now,dt)
                if self.exercise.name=="CLOSE_SLOW" or (self.scope=="gaze" and self.exercise.name=="GAZE"):
                    if not self.configure_auto("RELAX",raw):
                        return self.exit("Configuración ocular incompatible.")
                elif self.message:
                    for eye in self.auto.eyes.values():eye.open.clear()
                return cue
            return self.collect(lids,now,dt)
        if self.stage_start is None:
            self.stage_start=t
        else:
            self.spatial_elapsed+=dt
        self.poses.append(f)
        self.actions_stage=self.model.step.kind
        for k in CAMERAS:
            s=raw.get(k) or {}
            row=gaze.get(k)
            lid=lids.get(k)
            if row is None:
                self.actions[k]=self.eye_status[k]["gaze_reason"]
                continue
            if (row["kind"],row["id"])==self.seen.get(k):
                self.actions[k]="fotograma ya procesado"
                continue
            stamp=row["t"]
            pose=pose_at(self.poses,stamp)
            if pose is None:
                self.actions[k]="sin poses adyacentes a menos de 70 ms"
                continue
            self.seen[k]=(row["kind"],row["id"])
            reason=""
            if not row["valid"]:
                reason=self.eye_status[k]["gaze_reason"]
            elif not lid:
                reason="missing_area"
            elif row["id"]!=lid["id"] or abs(lid["t"]-row["t"])>MAX_SKEW:
                reason="unpaired_frame"
            elif self.model.refs and level(lid["area"],self.model.refs[k])<.35:
                reason="occluded"
            elif row["q"]<.15:
                reason="low_quality"
            if reason:
                row=dict(row,valid=False,features=None)
            if self.model.meters:
                side=next(side for side,cam in self.model.mapping.items() if cam==k)
                row["label"]=local_direction(pose,side)
                if row["label"] is None: continue
            # Stable time is already enforced by the renderer; retain an additional fixation margin.
            self.model.add(k,row,self.stage_start-.45,now)
            if self.model.last.get(k)!=stamp:
                self.actions[k]="margen de fijación o timestamp repetido"
                continue
            self.actions[k]=reason or "muestra incorporada"
            if reason:
                self.rejections[k][reason]+=1
            if len(self.collected[k])<180:
                self.collected[k].append(dict(id=row["id"],eye_t=stamp,pose_t=pose["t"],head=pose["head"],
                    rotation=pose["rotation"],left=pose["left"],right=pose["right"],target=pose["target"] if self.model.meters else None,
                    angular=pose["angular"],linear=pose["linear"],motion=motion(pose),clock_error=pose["uncertainty"],quality=row["q"],
                    state=row["state"],opening=row["opening"],features=row["features"],engine=row["kind"],source_generation=s.get("capture_generation"),
                    pupil=self.eye_status[k].get(self.gates[k].candidate_name) if row["valid"] else None,
                    areas=s.get("raw_class_areas_px") if s.get("frame_id")==row["id"] else None))
        if self.spatial_elapsed < self.model.step.duration: return self.cue()
        step=self.model.step
        previous_pending=set(self.model.pending)
        evidence={}
        for k in CAMERAS:
            rows=self.model.rows[k]
            evidence[k]=dict(rows=len(rows),gaze=sum(r["valid"] for r in rows),
                             quality_gaze=sum(bool(r["features"]) and r["q"]>=.15 for r in rows))
        idx=str(self.model.index)
        target=self.presented_target()
        distance=self.model.meters
        ok=self.model.finish()
        accepted=(self.model.admitted if self.model.flex else
                  (previous_pending if ok else previous_pending-self.model.pending)-self.model.repairing)
        self.attempt=dict(index=int(idx),stage=step.kind,attempt=self.point_misses+1,
                          nominal=step.target,presented=target,meters=distance,
                          rejected={k:dict(v) for k,v in self.rejections.items()},
                          accepted=sorted(accepted),passed=ok and bool(accepted) and not self.model.repairing,
                          evidence=evidence,criterion=self.model.problem or self.model.repair_message)
        if step.kind in ("align_y","align_up","align_down"):
            self.attempt["correction"]=self.model.vertical_alignment.copy()
            self.attempt["optional"]=step.kind!="align_y"
        if step.kind=="depth":
            self.attempt["observation_only"]=True
            self.attempt["stereo_depth_calibrated"]=False
        if accepted:
            record=self.records.setdefault(idx,dict(kind=step.kind,eyes={}))
            for k in accepted: record["eyes"][k]=self.collected[k]
        if self.model.complete:
            candidate=self.model.profile()
            if not vr_profile_ok(candidate): return self.exit("Perfil rechazado por calidad insuficiente.")
            self.candidate=candidate
            candidate.update(rotation_by_camera=dict(self.orientation),headset=f.get("headset"),
                             final_ipd_m=ipd)
            self.mode="complete"
            if self.compact:self.next_screen("SUCCESS",.55)
            else:self.next_screen("COMPLETE",4.1)
            return self.cue()
        self.model.repair_message=""
        self.reset_point()
        self.point_misses=0 if ok else self.point_misses+1
        if not ok:
            # Keep the peer's accepted anchor. Bound attempts even if the
            # pupil is visible at centre but cannot be measured at the edge.
            exhausted=self.point_misses>=(2 if self.compact else 4) or self.model.repair_limit
            if self.compact:
                action="FACE_FRONT" if step.kind=="fit" else "RETRY_POINT"
                self.next_screen("RETRY_FIT" if exhausted else action,2.7)
            else:self.next_screen("FAILED" if exhausted else "RELAX",4. if exhausted else 3.)
        return self.cue()


def player_args(diagnostic, player_log, screen=None):
    # The Windows mirror can fill the monitor independently of the XR render targets.
    mode = (["-batchmode","-nographics"] if diagnostic else
            ["-screen-fullscreen","1","-window-mode","borderless"])
    if screen is not None and not diagnostic:
        size=screen.size()
        scale=screen.devicePixelRatio()
        mode+=["-screen-width",str(round(size.width()*scale)),
               "-screen-height",str(round(size.height()*scale))]
    return mode+["-logFile",str(player_log.resolve())]


class VRObservatory(QObject):
    exited=Signal(str)
    def __init__(self,eyes,identity,commit,parent):
        super().__init__(parent)
        self.eyes,self.identity,self.commit=eyes,identity,commit
        self.session=self.child=self.sock=None
        self.checkpoint=None
        self.trace=None
        self.server=QTcpServer(self)
        self.server.newConnection.connect(self.accept)
        self.watch=QTimer(self,interval=500)
        self.watch.timeout.connect(self.monitor)

    def begin(self,scope="full",lid_record=None):
        if self.session: return
        if self.checkpoint and self.checkpoint.scope!=scope:
            self.checkpoint=None
        if scope=="gaze" and not self.checkpoint and not lid_profiles.valid(lid_record):
            self.exited.emit("Falta el perfil de párpados.")
            return
        exe=ROOT/"runtime/observatory_vr/PandoraObservatory.exe"
        if not exe.is_file():
            self.exited.emit("Falta el reproductor Unity VR en runtime/observatory_vr."); return
        import psutil
        if any((p.info.get("name") or "").lower()=="vrchat.exe" for p in psutil.process_iter(["name"])):
            self.exited.emit("Sal de la sesión inmersiva de VRChat y vuelve a iniciar el Observatorio."); return
        if not self.server.listen(QHostAddress.SpecialAddress.LocalHost,0):
            self.exited.emit("No se pudo abrir el canal local con Unity."); return
        self.token=secrets.token_hex(32)
        env=QProcessEnvironment.systemEnvironment()
        env.insert("PANDORA_VR_PORT",str(self.server.serverPort()))
        env.insert("PANDORA_VR_TOKEN",self.token)
        try:
            self.trace=SessionTrace()
        except OSError as exc:
            self.server.close()
            self.exited.emit("No se pudo abrir el diagnóstico VR: "+str(exc))
            return
        self.reason=""
        self.packet=0
        self.pending_ack={}
        self.last_clock=None
        self.last_state=None
        self.last_hand=None
        self.last_samples={}
        self.last_motion=0.
        self.last_display=None
        owner=self.parent()
        self.session=self.checkpoint or Trial(self.eyes,self.identity,self.commit,classic=True,compact=True,
                scope=scope,lid_record=lid_record,save_lids=getattr(owner,"commit_lid_profile",None))
        if scope!="lids" and not self.checkpoint and hasattr(owner,"new_classic_setup"):
            self.session.auto=owner.new_classic_setup()
        if owner is not None and hasattr(owner,"translations"):
            self.session.copy={key:owner.tr("vr_"+key) for key in words("es")}
        resume=bool(self.checkpoint)
        self.checkpoint=None
        if resume:
            if self.session.mode=="step":
                self.session.resume_spatial()
            elif self.session.mode=="sweep":
                # A new player creates a new world anchor. Retain eyelid
                # references, but never mix two tracking spaces in one sweep.
                self.session.suspended=False
                self.session.sweep=DotRange() if self.session.compact else HeadRange()
                if self.session.auto:
                    for eye in self.session.auto.eyes.values():eye.groups.clear()
                self.session.reset_point()
                self.session.next_screen()
            else:
                self.session.reset_point()
            self.session.last_tick=self.session.deadline=None
            self.session.sound=""
            if self.session.mode=="exercise":
                ex=self.session.exercise
                if ex.name in ("REOPEN","OPEN_ONE"): ex.again("resume")
                else: ex.reset()
            self.session.seen.clear()
            self.session.gates={k:self.session.gate_type() for k in CAMERAS}
            self.session.since=self.session.issue_since=None
            self.session.last_pose=0.
            self.session.problem=""
        self.trace.event("start",resume=resume,scope=scope,wall_time=time.time(),
                         mode=self.session.mode,index=self.session.model.index)
        self.child=QProcess(self)
        self.child.setProcessEnvironment(env)
        self.child.setWorkingDirectory(str(exe.parent))
        self.child.finished.connect(self.ended)
        self.child.errorOccurred.connect(self.process_error)
        self.last=time.perf_counter()
        self.authed=False
        diagnostic=env.value("PANDORA_VR_LINK_CHECK")=="1"
        player_log=self.trace.directory/"Unity.log"
        if player_log.exists():
            try: player_log.replace(player_log.with_suffix(".previous.log"))
            except OSError: pass
        self.child.start(str(exe),player_args(diagnostic,player_log,
                         owner.screen() if hasattr(owner,"screen") else None))
        self.watch.start()

    def accept(self):
        while self.server.hasPendingConnections():
            s=self.server.nextPendingConnection()
            if self.sock is not None: s.abort(); s.deleteLater(); continue
            self.sock=s
            s.setReadBufferSize(16384)
            s.readyRead.connect(self.read)
            s.disconnected.connect(self.disconnected)

    def disconnected(self):
        s=self.sender()
        if self.sock is s:
            self.sock=None
            if self.trace:
                self.trace.event("socket_closed",authenticated=self.authed,reason=s.errorString())
        s.deleteLater()

    def read(self):
        s=self.sender()
        while self.session and s is self.sock and s.canReadLine():
            try:
                line=bytes(s.readLine(8192))
                if not line.endswith(b"\n"): raise ValueError()
                f=json.loads(line)
                if not secrets.compare_digest(self.token,f["token"]): raise ValueError()
                self.authed=True
                self.last=time.perf_counter()
                if f["type"]=="sync": cue={"host":self.last}
                elif f["type"]=="frame":
                    cue=self.session.tick(f,self.last)
                    self.packet+=1
                    cue.update(packet=self.packet,sent=time.perf_counter())
                    self.record(f,cue)
                else: raise ValueError()
                s.write(json.dumps(cue,allow_nan=False,ensure_ascii=False).encode()+b"\n")
            except (KeyError,TypeError,ValueError,IndexError,StopIteration) as exc:
                self.trace.event("protocol_error",error=type(exc).__name__)
                s.abort(); break
        if self.sock is s and s.bytesAvailable()>=8192 and not s.canReadLine(): s.abort()

    def record(self, f, cue):
        trial=self.session
        display=(f["seq"],f.get("textVisible"),f.get("orbVisible"),f.get("actionReady"),trial.display_block,
                 f.get("targetInView"),f.get("targetDrawn"))
        if display!=self.last_display:
            self.last_display=display
            self.trace.event("presentation",stage=trial.activity,seq=f["seq"],text=f.get("textVisible"),
                             orb=f.get("orbVisible"),green=bool(not trial.compact and f.get("actionReady")),
                             action_ready=f.get("actionReady"),blocked=trial.display_block,rendered=f.get("rendered"),
                             drawn=f.get("targetDrawn"),in_view=f.get("targetInView"),
                             left_view=f.get("screenLeft"),right_view=f.get("screenRight"))
        if trial.clock_reason!=self.last_clock:
            self.trace.event("clock",reason=trial.clock_reason or "sincronizado",bound_ms=f["uncertainty"]*1000,
                             pose_age_ms=(self.last-f["t"])*1000)
            self.last_clock=trial.clock_reason
        reason=""
        if trial.attempt:
            reason=trial.attempt.get("criterion","")
            self.trace.event("stage_result",**trial.attempt)
            trial.attempt=None
        stage=trial.activity
        if trial.mode=="sweep" and not trial.message and not trial.display_block and f["seq"]==trial.seq and f["settled"] and f["t"]-self.last_motion>=.05:
            self.last_motion=f["t"]
            self.trace.event("head_motion",stage=stage,t=f["t"],head=f["head"],rotation=f["rotation"],
                             front=f.get("frontRotation"),origin=f.get("frontOrigin"),revision=f.get("frontRevision"),
                             left=f["left"],right=f["right"],
                             target=f["target"],focused=f["focused"],tracked=f["tracked"],settled=f["settled"],
                             angular=f["angular"],linear=f["linear"],provided=motion(f),derived=f.get("derived"),
                             observations={k:v.get("frame_id") for k,v in trial.eye_status.items()})
        while trial.audio_events:
            self.trace.event("audio",**trial.audio_events.popleft())
        state=(trial.mode,trial.model.index,stage,trial.seq,trial.problem or trial.outcome)
        if state!=self.last_state:
            self.trace.event("transition",previous=self.last_state,next=state,
                             reason=state[-1] or reason or stage, retry_count=trial.failed_reads,
                             retry_trigger=f.get("retrySeq")==f["seq"], audio_ack=f.get("audioAck"))
            self.last_state=state
        hands=[f.get(k) for k in ("focused","stereo","tracked","stable","controllers","leftHand","rightHand","xrState","audioReady")]
        if hands!=self.last_hand:
            self.trace.event("xr",xr_state=f.get("xrState"),audio_ready=f.get("audioReady"),focused=f["focused"],stereo=f["stereo"],tracked=f["tracked"],
                 stable=f["stable"],left=f.get("leftHand"),right=f.get("rightHand"))
            self.last_hand=hands
        ids={}
        for k,data in trial.eye_status.items():
            jeo=data.get("jeo") or {}
            signature=(jeo.get("frame_id"),jeo.get("source_generation"),data["gaze"],data["frame_id"],data["source_generation"],data["reason"],data["camera"],data["recent"],data["discarded_generation"])
            if signature!=self.last_samples.get(k):
                self.trace.event("eye",eye=k,packet=self.packet,sent=cue["sent"],**data)
                ids[k]=dict(ritnet=data["frame_id"],classic=(data.get("classic_pupil") or {}).get("frame_id"))
                self.last_samples[k]=signature
            decision=trial.actions.get(k)
            if decision and decision!="fotograma ya procesado" and (k in ids or decision=="muestra incorporada"):
                self.trace.event("decision",eye=k,frame=data["frame_id"],stage=trial.actions_stage,reason=decision)
        ack=f.get("ack")
        if ack in self.pending_ack:
            self.trace.event("unity_receipt",packet=ack,frames=self.pending_ack.pop(ack),
                receipt=f.get("receiptHost"),eye1_ms=f.get("eye1AgeMs"),eye2_ms=f.get("eye2AgeMs"),
                jeo1_ms=f.get("jeo1AgeMs"),jeo2_ms=f.get("jeo2AgeMs"),clock_bound_ms=f["uncertainty"]*1000,pose_age_ms=(self.last-f["t"])*1000)
        if ids:
            self.pending_ack[self.packet]=ids
            if len(self.pending_ack)>64: self.pending_ack.pop(next(iter(self.pending_ack)))

    def monitor(self):
        if not self.session:return
        stale=time.perf_counter()-self.last
        if stale>(6 if self.authed else 55):
            self.trace.event("ipc_timeout",elapsed=stale,authenticated=self.authed)
            self.stop(self.session.outcome or "Timeout IPC con Unity.",recover=not self.session.outcome)

    def process_error(self,error):
        if not self.session: return
        self.trace.event("player_error",error=error.name,detail=self.child.errorString())
        if error==QProcess.FailedToStart: self.ended(None,None)

    def ended(self,code=None,status=None):
        if not self.session: return
        reason=self.reason or self.session.outcome
        if not reason and self.session.suspended:
            self.checkpoint=self.session
            reason="Fijación pendiente. Se conserva el progreso en memoria."
        if not reason:
            reason="Unity perdió el enlace IPC." if code==3 else "Salida inesperada del reproductor."
            self.checkpoint=self.session
        if self.checkpoint:
            reason+=" Pulsa iniciar para reintentar la etapa."
        self.trace.event("player_exit",code=code,status=getattr(status,"name",None),
                         reason=reason,retry=bool(self.checkpoint),last_state=self.last_state)
        self.cleanup(reason)

    def cleanup(self,msg):
        self.watch.stop()
        self.session=None
        self.server.close()
        if self.sock: self.sock.abort()
        p=self.child
        self.child=None
        if p: p.deleteLater()
        if self.trace:
            self.trace.close()
            self.trace=None
        self.exited.emit(msg)

    def stop(self,message="Sesión VR interrumpida.",recover=False):
        if not recover: self.checkpoint=None
        if not self.session:return
        self.reason=message
        self.trace.event("stop",reason=message,recover=recover)
        if recover: self.checkpoint=self.session
        else: self.session.exit(message)
        p=self.child
        if p and p.state()!=QProcess.NotRunning:
            p.kill()  # Only the player launched by this QProcess.
            p.waitForFinished(1200)
        if self.session:self.cleanup(message)

