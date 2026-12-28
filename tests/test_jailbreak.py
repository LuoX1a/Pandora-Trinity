import copy
import unittest
from unittest.mock import Mock
import numpy as np

from pandora.trinity import SEMANTIC_CONTRACT as GAZE_CONTRACT
from pandora.trinity.eye_dynamics import CAMERAS, Exercises, Signal, band, surface, level, widen, PersonalRuntime
from pandora.trinity.ocular_runtime import ocular_snapshot
from pandora.trinity.vr_session import Trial
from pandora.trinity.vr_words import words
from test_trinity_vr import frame, reading


def obs(t,value,gen=1):
    return dict(t=t,area=value,id=round(1000*t),generation=gen,kind="raw_area",continuous=True)


def refs():
    return {k:dict(natural=band([10000]*25,10000),closed=band([1000]*15,10000),
                   wide=14000,squint=5500) for k in CAMERAS}


def fixture(name):
    e=Exercises()
    e.refs=refs()
    e.index=e.sequence.index(name)
    return e


def drive(e,pairs):
    for a,b in pairs:
        t=10+e.elapsed
        status=e.feed(dict(eye1=obs(t,a),eye2=obs(t,b)),dict.fromkeys(CAMERAS,True),.04)
        if status:
            return status


class DynamicsTests(unittest.TestCase):
    def test_surface_no_reclassification(self):
        data=reading("eye1",1,(0,0),.12)
        r=surface(data,None)
        self.assertEqual((r["sclera"],r["iris"],r["pupil"],r["area"]),(25200,8400,8400,42000))
        self.assertIs(surface(data,r),r)
        n=surface(reading("eye1",1.04,(0,0),.08),r)
        self.assertEqual(n["delta"],-14000)
        self.assertFalse(surface(reading("eye1",2,(0,0),.08),r)["continuous"])
        self.assertIsNone(surface(dict(data,raw_class_areas_px=(0,0,0,0)),None))

    def test_slow_closure_residue_no_speed_deadline_and_reopen(self):
        e=fixture("CLOSE_SLOW")
        slow=[(10000-90*i,10000-84*i) for i in range(100)]
        self.assertEqual(drive(e,slow+[(990,1590)]*30),"next")
        self.assertNotIn("reopened",e.refs["eye1"])
        self.assertEqual(drive(e,[(1200,1550)]*60+[(10000,9800)]*16),"next")
        self.assertTrue(e.refs["eye2"]["reopened"])
        self.assertAlmostEqual(e.refs["eye1"]["closed"]["value"],990,delta=100)

    def test_blank_without_transition_and_partial_plateau_do_not_certify(self):
        for values in ([(0,0)]*275,[(7000,6900)]*275):
            e=fixture("CLOSE_SLOW")
            self.assertEqual(drive(e,values),"retry")
            self.assertFalse(e.proposed)
        e=fixture("CLOSE_SLOW")
        self.assertEqual(drive(e,[(10000,10000)]*5+[(8500,8000)]*5+[(5000,5000)]*5+[(0,0)]*30),"next")
        self.assertEqual(drive(e,[(0,0)]*425),"retry")
        self.assertEqual(e.name,"RELAX")

    def test_bilateral_cannot_identify_wink_and_other_eye_can_recover(self):
        e=fixture("LEFT")
        self.assertIsNone(drive(e,[(2000,2200)]*16))
        self.assertIsNone(drive(e,[(1200,6900)]*24))
        self.assertEqual(drive(e,[(10000,10000)]*5+[(1200,6900)]*24),"next")
        self.assertEqual(e.confirmations,[{},{}])
        self.assertEqual(drive(e,[(9800,10000)]*18),"next")
        self.assertEqual(e.confirmations[0],dict(left="eye1"))
        self.assertIsNone(drive(e,[(1000,9800)]*50))
        self.assertEqual(e.name,"RIGHT")

    def test_widen_optional_never_redefines_normal(self):
        e=fixture("WIDEN")
        for v in e.refs.values(): v.pop("wide")
        snapshot=copy.deepcopy(e.refs)
        self.assertEqual(drive(e,[(10200,10000)]*130),"next")
        self.assertEqual(snapshot,e.refs)
        r=refs()["eye1"]
        self.assertEqual([level(a,r) for a in (1000,5500,10000,14000)],[0,.5,1,1])
        self.assertEqual([widen(a,r) for a in (10000,14000)],[0,1])

    def test_tracking_loss_distinct_from_closed(self):
        r=refs()["eye1"]
        s=Signal()
        self.assertIsNone(s.update(obs(1,0),r,1))
        s.update(obs(1.04,10000),r,1.04)
        self.assertIsNone(s.update(obs(1.08,0),r,1.08))
        s.update(obs(1.12,4100),r,1.12)
        self.assertTrue(s.update(obs(1.16,0),r,1.16)["closed"])
        self.assertTrue(s.update(obs(1.22,9900),r,1.22)["blink"])
        self.assertIsNone(s.update(obs(1.26,1000,2),r,1.26))
        self.assertIsNone(s.update(obs(2,10000),r,2.24))

    def test_binocular_monocular_no_candidates(self):
        personal=PersonalRuntime()
        models={k:dict(bias=[x,.2],weights=np.zeros((6,2)),mean=np.zeros(6),scale=np.ones(6))
                for k,x in zip(CAMERAS,(.15,.22))}
        profile=dict(gaze_contract=GAZE_CONTRACT,references=refs(),mapping=dict(left="eye2",right="eye1"),models=models)
        def run(t,a,b,valid=True):
            gaze={k:dict(kind="ritnet_pupil",t=t,id=round(1000*t),q=.9,features=[1]*6,valid=valid) for k in CAMERAS}
            return personal.update(profile,gaze,dict(eye1=obs(t,a),eye2=obs(t,b)),t)
        self.assertEqual(run(1,10000,10000)["mode"],"binocular")
        out=run(1.04,1300,14000)
        self.assertEqual(out["mode"],"monocular_left")
        self.assertEqual(out["eyes"]["right"]["gaze"],[.22,.2])
        values,keys=ocular_snapshot(out)
        self.assertEqual(values["left_wide"],1.)
        self.assertNotEqual(values["right_closure"],values["left_closure"])
        self.assertIsNone(run(1.08,1300,1200)["gaze"])
        self.assertIsNone(run(1.12,10000,10000,False)["gaze"])
        rows={k:dict(kind="ritnet_pupil",t=1.16,id=1160,q=.9,features=[1]*6,valid=True) for k in CAMERAS}
        left=personal.update(profile,rows,dict(eye2=obs(1.16,10000)),1.16)
        self.assertEqual(left["mode"],"monocular_left")
        self.assertIsNone(left["eyes"]["right"]["openness"])
        self.assertIsNone(left["eyes"]["right"]["measured_gaze"])
        self.assertEqual(left["eyes"]["right"]["gaze"],left["eyes"]["left"]["gaze"])
        self.assertNotIn("right_lid",ocular_snapshot(left)[1])
        self.assertIsNone(personal.update(profile,rows,{},1.17)["gaze"])

    def test_focus_pause_and_current_exercise_watchdog(self):
        t=Trial(lambda:{},lambda:("key",1,1),Mock())
        t.mode="exercise"
        t.exercise=fixture("RELAX")
        for i in range(90):
            t.tick(dict(frame(i+1,t.seq),focused=False),i+1)
        self.assertEqual(t.exercise.elapsed,0)
        t.exercise=fixture("CLOSE_SLOW")
        t.tick(frame(101,t.seq),101)
        cue=t.tick(frame(114,t.seq),114)
        self.assertEqual(cue["sound"],"retry")
        self.assertEqual(t.exercise.name,"CLOSE_SLOW")
        self.assertFalse(t.candidate)

    def test_no_intro_progress_without_sound_ack_or_controller(self):
        t=Trial(lambda:{},lambda:("key",1,1),Mock())
        t.mode="exercise"
        t.exercise=fixture("AUDIO_OK")
        for i in range(130):
            now=100+i*.04
            t.tick(frame(now,t.seq),now+.001)
        self.assertEqual(t.exercise.name,"AUDIO_OK")
        self.assertEqual(t.activity,"RETRY")
        for i in range(200):
            now=110+i*.04
            t.tick(dict(frame(now,t.seq),controllers=False),now+.001)
        self.assertEqual(t.activity,"RETRY")

    def test_approved_translations(self):
        for lang in ("es","en","ja","zh","de"):
            text=words(lang)
            self.assertEqual(len(text),62)
            self.assertTrue(all(text[k] for k in ("SHORT_CLOSE_SLOW","OPEN_FIRST","FACE_FRONT")))
            self.assertEqual(text["SUCCESS"],"✓")
            self.assertTrue(text["ALIGN"])
            self.assertTrue(all(text[k] for k in ("FIX_POINT","TURN_UP","TURN_DOWN","TURN_LEFT","TURN_RIGHT","RETURN_CENTER")))
            self.assertTrue(all(text[k] for k in Exercises.sequence))
            self.assertNotRegex(" ".join(text.values()),r"eye[12]|ellipse_geometry|Mira el orbe")
        self.assertEqual(words("de")["COMPLETE"],"Kalibrierung abgeschlossen.")
        self.assertEqual(words("zh")["COMPLETE"],"校准完成。")
        self.assertEqual(words("unknown"),words("en"))


    def test_segmentation_veto_without_changing_jeo(self):
        from pandora.trinity.hybrid_eye import HybridEyeGate,segmentation_support
        sample=reading("eye1",1,(0,0),.12)
        pupil=sample["jeo"]
        self.assertTrue(segmentation_support(pupil,sample)["valid"])
        empty=np.zeros((480,640),np.uint8)
        for changes in [dict(segmentation_raw=None),
                        dict(segmentation_raw=empty,raw_class_areas_px=[307200,0,0,0]),
                        dict(frame_id=1001),dict(source_generation=2),
                        dict(observed_monotonic=1.001)]:
            packet=dict(sample,**changes)
            report,gaze,_,_=HybridEyeGate().observe(packet,1.02,None,areas=True)
            self.assertFalse(report["gaze"])
            self.assertFalse(gaze and gaze["features"])
            self.assertIsNone(report["jeo"]["center"])
        empty[10:30,10:30]=1
        packet=dict(sample,segmentation_raw=empty,raw_class_areas_px=(306800,400,0,0))
        self.assertEqual(segmentation_support(pupil,packet)["reason"],"ellipse_on_background")
        self.assertTrue(pupil["valid"])

    def test_alternate_after_no_evidence_then_reconfirm_both(self):
        e=fixture("LEFT")
        for _ in range(2):
            self.assertEqual(drive(e,[(1000,1200)]*275),"retry")
        self.assertEqual(e.name,"RIGHT")
        for side in ("RIGHT","LEFT","LEFT","RIGHT"):
            self.assertEqual(e.name,side)
            pair=(10000,1200) if side=="LEFT" else (1200,10000)
            self.assertEqual(drive(e,[(10000,10000)]*5+[pair]*27),"next")
            self.assertEqual(e.name,"OPEN_ONE")
            self.assertEqual(drive(e,[(9900,9900)]*19),"next")
        self.assertEqual(e.confirmations,[dict(left="eye2",right="eye1")]*2)
        self.assertEqual(e.name,"WIDEN")

    def test_partial_peer_needs_positive_evidence_beyond_closed_noise(self):
        e=fixture("LEFT")
        e.refs["eye2"]["squint"]=3800
        for i in range(45):
            t=100+i*.04
            r=dict(eye1=obs(t,10000 if i<3 else 1200),eye2=obs(t,10000 if i<3 else 4600))
            self.assertIsNone(e.feed(r,dict.fromkeys(CAMERAS,True),.04))
        for i in range(45,75):
            t=100+i*.04
            r=dict(eye1=obs(t,1200),eye2=dict(obs(t,4600),iris=2000,pupil=1100))
            if e.feed(r,dict.fromkeys(CAMERAS,False),.04):
                break
        self.assertEqual(e.name,"OPEN_ONE")
        self.assertFalse(e.confirmations[0])

    def test_partial_peer_concordance_is_not_a_gaze_or_mapping(self):
        from pandora.trinity.eye_dynamics import partial_witness
        ref=refs()
        ref["eye2"]["natural"]["pupil"]=1200
        ref["eye2"]["closed"]["pupil_hi"]=40
        ref["eye1"]["closed"]["pupil_hi"]=50
        pairs=[dict(eye1=dict(obs(i*.04,1160),pupil=8,iris=60,pupil_supported=False),
                    eye2=dict(obs(i*.04,2600),pupil=860,iris=1020,pupil_supported=True)) for i in range(14)]
        self.assertTrue(partial_witness(pairs,"eye1","eye2",ref))
        for change in (dict(pupil_supported=False),dict(pupil=0),dict(area=1000)):
            trial=copy.deepcopy(pairs)
            for r in trial:
                r["eye2"].update(change)
            self.assertFalse(partial_witness(trial,"eye1","eye2",ref))
        self.assertFalse(partial_witness(pairs[:4],"eye1","eye2",ref))
        self.assertFalse(partial_witness(pairs,"eye2","eye1",ref))
