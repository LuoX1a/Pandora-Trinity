"""Deterministic protocol and geometry regression fixtures. No user profile or HMD evidence."""
import copy
import json
import gzip
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import numpy as np

from pandora.trinity.vr_session import Trial
from pandora.trinity.vr_calibration import CAMERAS, local_direction, ray, vr_profile_ok
from test_trinity_astra import observation
from pandora.trinity.head_range import TURNS, rotation


def point(x,y,z):
    return dict(x=x,y=y,z=z)


def turn_fixture(f,name,t,extent=14.):
    _,axis,sign=TURNS[name]
    half=np.radians(-sign*extent*min(1.,t/1.2))*.5
    q=dict(x=0.,y=0.,z=0.,w=float(np.cos(half)))
    q["x" if axis else "y"]=float(np.sin(half))
    f.update(rotation=q,angular=extent/1.2 if t<1.2 else 0.,stable=False)
    offset=rotation(q)[:,0]*.032
    f.update(left=point(*-offset),right=point(*offset))


def frame(t,seq=1):
    return dict(t=t,seq=seq,audioReady=True,audioAck=0,stereo=True,focused=True,tracked=True,stable=True,controllers=True,settled=True,
                rendered=True,textVisible=False,orbVisible=True,
                head=point(0,0,0),rotation=dict(x=0,y=0,z=0,w=1),left=point(-.032,0,0),right=point(.032,0,0),
                target=point(0,0,1.5),angular=0,linear=0,uncertainty=.001)


from pandora.trinity.ritnet_inference import INPUT_CONTRACT
TEST_MASK=np.zeros((480,640),np.uint8)
Y,X=np.ogrid[-240:240,-320:320]
ORDER=np.argsort((Y**2+X**2).ravel())


def reading(k,t,xy,opening):
    row=observation(k,t,xy,opening)
    from pandora.trinity.jeo_eye import GAZE_CONTRACT
    pupil=dict(contract=GAZE_CONTRACT,frame_id=row["id"],source_generation=1,t=t,size=(640,480),
               valid=row["valid"], reason="ok" if row["valid"] else "no_candidate", quality=row["q"],
               center=(row["features"][0]*640,row["features"][1]*480) if row["valid"] else None,
               axes=(72.,58.) if row["valid"] else None,angle_deg=12. if row["valid"] else None)
    count=round(opening*(350000 if k=="eye1" else 500000))
    raw=TEST_MASK.copy()
    raw.flat[ORDER[:count]]=1
    colored=count//5 if row["valid"] else 0
    raw.flat[ORDER[:2*colored]]=2
    raw.flat[ORDER[:colored]]=3
    if row["valid"]:
        x,y=map(round,pupil["center"])
        raw=np.roll(raw,(y-240,x-320),(0,1))
    return dict(raw_class_areas_px=(raw.size-count,count-2*colored,colored,colored),jeo=pupil,source_generation=1,capture_generation=1,observed_monotonic=t,frame_id=row["id"],frame_size_px=(640,480),rotation_clockwise=0,
                segmentation_raw=raw,input_contract=INPUT_CONTRACT,input_mapping=(0,0,640,480,0,170,400,300),
                geometry_valid=row["valid"],tracking_state=row["state"],quality_score=row["q"],
                ocular_geometry=dict(clipped=False,opening=opening,width=.45,fractions=(.5,.4,.1),surface_center=(.5,.5),gaze_features=row["features"]))


class VRTests(unittest.TestCase):
    def test_eye_origins_and_rotated_head(self):
        f=frame(1)
        self.assertGreater(local_direction(f,"left")[0],0)
        self.assertLess(local_direction(f,"right")[0],0)
        f.update(rotation=dict(x=0,y=2**-.5,z=0,w=2**-.5),left=point(0,0,0),target=point(1.5,0,0))
        np.testing.assert_allclose(local_direction(f,"left"),[0,0],atol=1e-10)

    def test_missing_sensors_focus_motion_cancel(self):
        commit=Mock()
        s=Trial(lambda:{},lambda:None,commit)
        f=frame(1)
        self.assertEqual(s.tick(f,1)["mode"],"prepare")
        self.assertIn("cámaras",s.problem)
        s.mode="step"
        s.stage_start=1
        f.update(t=2,focused=False)
        self.assertEqual(s.tick(f,2)["mode"],"step")
        self.assertIsNone(s.stage_start)
        self.assertEqual(s.model.index,0)
        s.tick(dict(f,command="cancel"),2.1)
        commit.assert_not_called()
        self.assertEqual(s.mode,"exit")

    def test_full_protocol_with_known_signals(self):
        self.run_protocol(automatic=False)

    def test_full_protocol_with_auto_roi(self):
        self.run_protocol(automatic=True)

    def test_direct_protocol_with_auto_roi(self):
        self.run_protocol(automatic=True,compact=True)

    def test_separate_lids_then_gaze(self):
        from pandora.trinity import lid_profiles
        p=self.run_protocol(False,True,"lids")
        self.assertTrue(lid_profiles.valid(p))
        self.assertFalse(vr_profile_ok(p))
        before=copy.deepcopy(p)
        full=self.run_protocol(True,True,"gaze",p)
        self.assertEqual(before,p)
        self.assertEqual(lid_profiles.extract(full),p)

    def run_protocol(self,automatic,compact=False,scope="full",lid_record=None):
        import cv2
        from pandora.trinity.classic_auto import AutoSession,full_frame,probe
        from pandora.trinity.classic_roi import detect,settings
        from pandora.trinity import CLASSIC_CONTRACT, SEMANTIC_CONTRACT
        config=settings((80,50,480,380),25)
        eyes={}
        commit=Mock(return_value=True)
        configs={k:full_frame((640,480)) if automatic else config for k in CAMERAS}
        save_lids=Mock(return_value=True)
        s=Trial(lambda:eyes,lambda:(str(configs),1,1),commit,classic=True,compact=compact,
                scope=scope,lid_record=lid_record,save_lids=save_lids)
        if automatic:
            s.auto=AutoSession(CAMERAS,lambda options:configs.update(options) is None)
        sounds=[]
        now=100.
        for _ in range(6000):
            now+=.04
            f=frame(now,s.seq)
            stage=s.model.step if s.mode=="step" else None
            depth=s.model.meters if stage else 0
            if compact:
                cue=s.cue()
                self.assertTrue(cue["direct"])
                f.update(actionReady=not cue["waitOpen"],targetDrawn=True,targetInView=True,
                         anchored=True,frontOrigin=point(0,0,0),frontRotation=f["rotation"],frontRevision=1)
                if s.mode=="sweep" and not s.message:
                    self.assertEqual(cue["text"],"")
                    f["target"]=point(*(ray((cue["x"],cue["y"]))*1.5))
            elif s.mode=="sweep" and s.activity in TURNS:
                turn_fixture(f,s.activity,s.sweep.elapsed,10. if s.activity=="TURN_DOWN" else 15.)
            if depth and not s.message:
                v=ray(s.presented_target())*depth
                f["target"]=point(*v)
            age=s.exercise.elapsed
            name=s.activity
            if scope=="gaze":
                self.assertNotIn(name,("CLOSE_SLOW","REOPEN","BLINK","LEFT","RIGHT","OPEN_ONE"))
            if scope=="lids":self.assertNotIn(s.mode,("sweep","demo","step"))
            if s.sound:
                sounds.append((s.sound,name))
                f["audioAck"]=s.sound_id
            if name in ("CLOSE_SLOW","LEFT","RIGHT","OPEN_ONE","REOPEN"):
                f["stable"]=False
            for k,side in (("eye1","right"),("eye2","left")):
                opening=.12
                if name=="SQUINT" and age>.35: opening=.072
                if name=="BLINK" and (.70<age<.82 or 1.44<age<1.57): opening=.017
                if name=="CLOSE_SLOW" or name in ("LEFT","RIGHT") and side==name.lower():
                    opening=max(.015,.12-age*.048)
                if name=="WIDEN" and age>.35: opening=.167
                eyes[k]=reading(k,now-.015,local_direction(f,side),opening)
                packet=eyes[k]
                image=np.full((480,640),150,np.uint8)
                if packet["jeo"]["valid"]:
                    cv2.circle(image,tuple(map(round,packet["jeo"]["center"])),24,10,-1)
                packet.pop("jeo")
                packet.update(classic_config=configs[k],classic_pupil=detect(
                    image,configs[k],packet["frame_id"],1,packet["observed_monotonic"]))
                if automatic:
                    packet["classic_probe"]=probe(image,packet["segmentation_raw"],packet["classic_pupil"],name)
            s.tick(f,now+.003)
            if scope=="lids" and s.mode=="saved":
                commit.assert_not_called()
                save_lids.assert_called_once()
                self.assertEqual([tone for tone,_ in sounds],["ok"]*3)
                self.assertIsNone(s.candidate)
                self.assertFalse(s.model.models)
                return json.loads(json.dumps(save_lids.call_args.args[0]))
            if s.mode=="demo": break
        self.assertEqual(s.mode,"demo",(s.model.index,s.problem,s.activity,s.exercise.reason,s.attempt))
        self.assertTrue(vr_profile_ok(s.candidate))
        if automatic:
            for k in CAMERAS:
                self.assertEqual(configs[k][1],20)
                self.assertLess(configs[k][0][2],640)
                self.assertTrue(s.records["classic_auto"][k]["locked"])
                self.assertEqual(s.records["classic_auto"][k]["samples"],20)
            self.assertEqual(s.bound,s.identity())
        self.assertEqual(s.candidate["gaze_contract"],CLASSIC_CONTRACT)
        self.assertFalse(vr_profile_ok(dict(s.candidate,head_range=None)))
        limits=s.candidate["head_range"]["limits"]
        if compact:
            self.assertEqual(s.candidate["head_range"]["contract"],"openxr_follow_dot_v1")
            self.assertTrue(all(limit>.40 for limit in limits.values()))
            self.assertNotIn("squint",s.candidate["validated_gestures"])
            bad=copy.deepcopy(s.candidate)
            bad["references"]["eye1"]["closed"]["descent_count"]=0
            self.assertFalse(vr_profile_ok(bad))
        else:
            self.assertLess(limits["up"],limits["down"])
        self.assertTrue(set(TURNS).issubset(s.records["head_range"]))
        self.assertEqual([tone for tone,_ in sounds],[] if scope=="gaze" else (["ok"]*3 if compact else ["ok","retry"]+["ok"]*5))
        self.assertEqual(s.candidate["references"]["eye1"]["natural"]["value"],42000)
        self.assertEqual(s.candidate["references"]["eye2"]["closed"]["value"],7500)
        if compact:
            self.assertNotIn("wide",s.candidate["references"]["eye2"])
        else:
            self.assertGreater(s.candidate["references"]["eye2"]["wide"],60000)
        self.assertFalse(vr_profile_ok(dict(s.candidate,confirmations=[])))
        commit.assert_not_called()
        self.assertEqual(s.candidate["mapping"],dict(left="eye2",right="eye1"))
        self.assertEqual(set(s.model.depth),{"0.8","3.0"})
        damaged=copy.deepcopy(s.candidate)
        damaged["binocular_angular"]["p90_deg"]=90
        self.assertFalse(vr_profile_ok(damaged))
        self.assertTrue(json.dumps(s.records))
        # Exercise the actual transaction in an isolated directory. A failed state
        # write must preserve the previous profile and remove the uncommitted evidence.
        from pandora_legacy_v4_1_1 import PandoraApp
        with tempfile.TemporaryDirectory() as tmp:
            owner=Mock()
            owner.state_path=Path(tmp)/"state"
            owner.ocular_key.return_value="fixture"
            owner.ocular_profiles={"fixture":{"old":True}}
            owner.ocular_assignments={}
            old={"persisted":((10,10,420,360),20)}
            owner.classic_auto_profiles=dict(old)
            owner._automatic_eyes.return_value=({k:Mock(classic_context=k,classic_config=configs[k])
                for k in CAMERAS} if automatic else {})
            owner.save_persistent_state.return_value=False
            self.assertFalse(PandoraApp.commit_vr_profile(owner,s.candidate,s.records))
            self.assertEqual(owner.classic_auto_profiles,old)
            self.assertEqual(owner.ocular_profiles,{"fixture":{"old":True}})
            self.assertFalse(list(Path(tmp).rglob("*.gz")))
            owner.save_persistent_state.return_value=True
            self.assertFalse(PandoraApp.commit_vr_profile(owner,dict(s.candidate,gaze_contract=SEMANTIC_CONTRACT),s.records))
            self.assertTrue(PandoraApp.commit_vr_profile(owner,s.candidate,s.records))
            self.assertEqual(owner.classic_auto_profiles,{**old,**configs} if automatic else old)
            with gzip.open(next(Path(tmp).rglob("*.gz")),"rt",encoding="utf8") as file:
                self.assertEqual(len(json.load(file)),len(s.records))
        self.assertTrue(s.tick(frame(now+.04,s.seq),now+.041)["gaze"])
        eyes.clear()
        self.assertFalse(s.tick(frame(now+.08,s.seq),now+.081)["gaze"])
        f=frame(now+.12,s.seq)
        s.tick(dict(f,command="finish"),now+.121)
        if compact:
            self.assertEqual(s.mode,"saved")
            self.assertEqual(s.cue()["text"],"✓")
            self.assertEqual(len(s.candidate["confirmations"]),1)
            self.assertEqual(set(s.candidate["single_winks"]),{"left","right"})
            bad=copy.deepcopy(s.candidate)
            bad["single_winks"]["left"]["reopened"]=False
            self.assertFalse(vr_profile_ok(bad))
            s.tick(frame(now+1.3,s.seq),now+1.301)
        self.assertEqual(s.mode,"exit")
        commit.assert_called_once()
        save_lids.assert_not_called()
        return commit.call_args.args[0]

    def test_stale_or_unsettled_pose_never_labels_eyes(self):
        eyes={k:reading(k,10,(0,0),.12) for k in CAMERAS}
        trial=Trial(lambda:eyes,lambda:("device",1),Mock())
        trial.mode="step"
        f=frame(10)
        for change in (dict(uncertainty=.08),dict(settled=False),dict(seq=91),
                       dict(left=f["right"]),dict(t=9.)):
            trial.tick(dict(f,**change),10.003)
        self.assertFalse(any(trial.model.rows.values()))
        trial.bound=("different",2)
        self.assertEqual(trial.tick(frame(11),11.001)["mode"],"exit")

