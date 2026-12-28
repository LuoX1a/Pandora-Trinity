"""No HMD, no network. Negative controls for gesture evidence and presentation."""
from unittest import TestCase
from unittest.mock import Mock
from pathlib import Path
from copy import deepcopy
from test_trinity_vr import frame,reading
from test_jailbreak import fixture,drive
from pandora.trinity.vr_session import Trial
from pandora.trinity.vr_calibration import vertical_reference,VRCalibration,CAMERAS,Step

class Evidence(TestCase):
    def test_static_image_cannot_substitute_for_motion(self):
        for name,pair in [('CLOSE_SLOW',(10000,10000)),('CLOSE_SLOW',(4000,4000)),
                         ('SQUINT',(5500,5500)),('SQUINT',(8850,8850)),('BLINK',(10000,10000)),
                         ('LEFT',(1100,10000)),('RIGHT',(10000,1100))]:
            with self.subTest(name=name,pair=pair):
                ex=fixture(name)
                self.assertEqual(drive(ex,[pair]*430),'retry')
                self.assertFalse(ex.proposed)
                self.assertFalse(ex.pending)

    def test_squint_after_confirmed_open_pose(self):
        e=fixture("SQUINT")
        self.assertEqual(drive(e,[(9800,10000)]*10+[(6100,5500)]*31),"next")
        self.assertEqual(e.refs["eye2"]["squint"],5500)

    def test_wide_from_first_frame_is_skipped_not_measured(self):
        e=fixture("WIDEN")
        for ref in e.refs.values():ref.pop("wide")
        self.assertEqual(drive(e,[(14500,14500)]*140),"next")
        self.assertFalse(any("wide" in ref for ref in e.refs.values()))

    def test_pupil_contradiction_vetoes_low_plateau(self):
        e=fixture("CLOSE_SLOW")
        for r in e.refs.values():r["natural"]["pupil"]=1000
        for i in range(120):
            t=20+i*.04
            area=10000 if i<12 else 5200 if i<22 else 2500
            rows={k:dict(area=area,pupil=897,id=i,t=t,generation=1) for k in CAMERAS}
            self.assertIsNone(e.feed(rows,dict.fromkeys(CAMERAS,True),.04))
        self.assertFalse(e.proposed)
        self.assertIn("pupil_still_exposed",e.reason)

    def test_presentation_guard_even_if_unity_claims_settled(self):
        for mode in ("exercise","sweep","step"):
            raw={}
            trial=Trial(lambda:raw,lambda:("key",1,1),Mock())
            trial.mode=mode
            trial.exercise=fixture("RELAX")
            for i in range(130):
                t=20+i*.04
                f=frame(t,trial.seq)
                for k in CAMERAS:raw[k]=reading(k,t-.015,(0,0),.12)
                case=i%5
                if case==0:f["textVisible"]=True
                if case==1:f["orbVisible"]=False
                if case==2:del f["textVisible"]
                if case==3:f["rendered"]=False
                if case==4:f["settled"]=False
                trial.tick(f,t+.0001)
            self.assertEqual(trial.sweep.elapsed,0)
            self.assertEqual(trial.exercise.elapsed,0)
            self.assertEqual(trial.spatial_elapsed,0)
            self.assertFalse(trial.exercise.buffer)
            self.assertFalse(trial.poses)
            self.assertFalse(any(trial.model.rows.values()))
            trial.commit.assert_not_called()

    def test_pause_excludes_old_pixels_after_caption(self):
        raw={}
        t=Trial(lambda:raw,lambda:("key",1,1),Mock())
        t.mode="exercise"
        t.exercise=fixture("RELAX")
        for i in range(7):
            now=2+i*.04
            for k in CAMERAS:raw[k]=reading(k,now-.018,(0,0),.12)
            t.tick(dict(frame(now,t.seq),textVisible=i<5),now+.001)
        self.assertEqual(len(t.exercise.buffer),1)
        self.assertGreater(t.exercise.buffer[-1]["eye1"]["t"],2.2)

    def test_wink_hold_without_orb_never_confirms(self):
        t=Trial(lambda:{},lambda:("key",1,1),Mock())
        t.mode="exercise"
        t.exercise=fixture("LEFT")
        for i in range(401):
            now=10+i*.04
            t.tick(dict(frame(now,t.seq),orbVisible=False,textVisible=True),now+.001)
        self.assertFalse(t.exercise.pending)
        self.assertTrue(any(e["sound"]=="retry" for e in t.audio_events))
        self.assertFalse(any(e["sound"]=="ok" for e in t.audio_events))

    def test_frozen_pupil_cannot_train_separated_targets(self):
        m=VRCalibration()
        m.flex=True
        for i in range(15):
            m.rows["eye1"].append(dict(t=i*.04,q=.8,valid=True,kind="ritnet_pupil",features=[.5]*6,label=[0,0]))
        self.assertTrue(m._per_eye(Step("fit","",1,(0,0)),"eye1",m.rows["eye1"]))
        for r in m.rows["eye1"]:r["label"]=[.5,0]
        self.assertFalse(m._per_eye(Step("fit","",1,(.78,0)),"eye1",m.rows["eye1"]))
        self.assertEqual(len(m.anchors["eye1"]),1)

    def test_no_alignment_leak_and_invalid_reference_blocks(self):
        model=dict(mean=[0]*6,scale=[1]*6,weights=[[0,0]]*6,bias=[.1,.07])
        rows=[dict(kind="ritnet_pupil",q=.8,t=i*.04,valid=True,features=[.5]*6,label=[.11,.18]) for i in range(20)]
        original=deepcopy(model)
        out,info=vertical_reference(model,rows)
        self.assertEqual(model,original)
        self.assertEqual(out['bias'],[.1,.18])
        self.assertAlmostEqual(info['delta_y'],.11)
        self.assertIsNone(vertical_reference(model,rows[:6]))
        self.assertIsNone(vertical_reference(model,[rows[0]]*30))
        self.assertIsNone(vertical_reference(model,[dict(r,label=[0,1]) for r in rows]))
        self.assertIsNone(vertical_reference(model,[dict(r,label=[0,(-1)**i*.38]) for i,r in enumerate(rows)]))
        self.assertIsNone(vertical_reference(model,[dict(r,valid=i<9) for i,r in enumerate(rows)]))

    def test_unity_presentation_contract(self):
        src=(Path(__file__).parents[1]/"unity/ObservatorioVR/Assets/ObservatoryVR.cs").read_text(encoding="utf8")
        self.assertIn("ready && !textVisible && anchored",src)
        self.assertIn("ready && !textVisible && cue.gaze",src)
        self.assertIn("Now-textChanged<.25",src)
        self.assertIn("orb.activeSelf && !textVisible",src)
        self.assertIn("textVisible=textVisible",src)

    def test_bad_depth_fixation_is_not_binocular_evidence(self):
        m=VRCalibration()
        m.index=next(i for i,s in enumerate(m.steps) if s.kind=="depth")
        m.models={k:dict(mean=[0]*6,scale=[1]*6,weights=[[0,0]]*6,bias=[.8,0]) for k in CAMERAS}
        for k in CAMERAS:
            for i in range(20):
                m.rows[k].append(dict(kind="ritnet_pupil",valid=True,t=1+i*.04,
                                      features=[.5]*6,label=[0,0],q=.9))
        self.assertFalse(m._bilateral(m.step,m.rows))
        self.assertFalse(m.depth)

    def test_alignment_stage_requires_evidence_then_uses_separate_holdouts(self):
        from test_ritnet_pupil_route import route
        m=route(lambda m,k:m.step.kind=="align_y")
        self.assertFalse(m.complete)
        self.assertEqual(m.step.kind,"align_y")
        self.assertFalse(m.vertical_alignment)
        self.assertIsNone(m.profile())
        m=route(lambda m,k:m.step.kind=="align_y" and k=="eye1")
        self.assertTrue(m.complete)
        self.assertEqual(set(m.vertical_alignment),{"eye2"})
        self.assertEqual(len(m.checked["eye1"]),3)

    def test_timed_recording_is_distinct_from_interactive(self):
        from tools.quest_take import plan
        self.assertIn('CLOSE_SLOW',[s[0] for s in plan()])
        # Repeated fresh frames but deliberately no closure.
        data={}
        trial=Trial(lambda:data,lambda:("key",1,1),Mock())
        trial.mode="exercise"
        trial.exercise=fixture("CLOSE_SLOW")
        for i in range(300):
            t=10+i*.04
            for k in CAMERAS:data[k]=reading(k,t-.01,(0,0),.12)
            trial.tick(frame(t,trial.seq),t+.001)
        self.assertEqual(trial.exercise.name,"CLOSE_SLOW")
        self.assertFalse(trial.exercise.proposed)
        self.assertFalse(any(e.get("sound")=="ok" for e in trial.audio_events))
        self.assertTrue(any(e.get("sound")=="retry" for e in trial.audio_events))
        trial.commit.assert_not_called()

