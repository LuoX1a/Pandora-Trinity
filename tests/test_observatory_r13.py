"""R13 regressions use local test observations, never a real user profile."""
from unittest import TestCase
from unittest.mock import Mock
from pandora.trinity.vr_session import Trial
from pandora.trinity.eye_dynamics import Exercises, PersonalRuntime, CAMERAS
from pandora.trinity.vrchat_eyes import native_eyes, CLOSURE
from pandora.trinity.ocular_runtime import ocular_snapshot
from pandora.trinity import CLASSIC_CONTRACT
from test_jailbreak import refs,obs,drive
from test_trinity_vr import frame,reading


class Direct(TestCase):
    def closure(self):
        e=Exercises(compact=True)
        e.refs={k:dict(natural=ref["natural"]) for k,ref in refs().items()}
        e.index=e.sequence.index("CLOSE_SLOW")
        return e

    def test_already_closed_cannot_be_learned(self):
        e=self.closure()
        self.assertIsNone(drive(e,[(500,500)]*45))
        self.assertFalse(e.both_open)
        self.assertEqual(drive(e,[(500,500)]*125),"retry")
        self.assertEqual(e.events[-1][1],"await_open_pair")
        self.assertFalse(e.proposed)
        self.assertEqual(e.name,"CLOSE_SLOW")

    def test_open_flat_or_instantly_blank_is_not_a_closure(self):
        for val in [10000,0]:
            e=self.closure()
            self.assertEqual(drive(e,[(10000,10000)]*12+[(val,val)]*270),"retry")
            self.assertNotIn("closure_pixels",e.records)

    def test_partial_sample_is_measured_and_requires_reopen(self):
        e=self.closure()
        self.assertNotIn("SQUINT",e.sequence)
        self.assertNotIn("HEAD",e.sequence)
        descent=[(9100,8700),(6100,5400),(4100,3200)]
        self.assertEqual(drive(e,[(10000,10000)]*6+descent+[(1700,850)]*20),"next")
        self.assertEqual(e.name,"REOPEN")
        self.assertNotIn("closed",e.refs["eye1"])
        self.assertEqual(drive(e,[(10000,10000)]*12),"next")
        self.assertEqual(e.name,"BLINK")
        for i,k in enumerate(CAMERAS):
            self.assertIn(e.refs[k]["squint"],[x[i] for x in descent])
            self.assertEqual(e.refs[k]["closed"]["count"],14)

    def test_text_outside_fov_and_undrawn_target_cannot_score(self):
        data={}
        session=Trial(lambda:data,lambda:("key",1,1),Mock(),classic=True,compact=True)
        session.mode="exercise"
        session.exercise.index=session.exercise.sequence.index("RELAX")
        for i in range(24):
            t=2+i*.04
            data.update({k:reading(k,t-.01,(0,0),.12) for k in CAMERAS})
            f=dict(frame(t,session.seq),targetDrawn=i%3!=0,targetInView=i%3!=1,
                   actionReady=True,textVisible=i%3==2)
            session.tick(f,t+.001)
        self.assertFalse(session.exercise.buffer)
        self.assertEqual(session.exercise.elapsed,0)
        session.commit.assert_not_called()

    def test_recovery_stays_on_same_gesture(self):
        data={}
        session=Trial(lambda:data,lambda:("key",1,1),Mock(),classic=True,compact=True)
        session.mode="exercise"
        session.exercise=self.closure()
        times=[]
        # Include the open check, the retry prompt and the return to centre.
        for i in range(310):
            t=2+i*.04
            value=1400 if not times else 10000
            for k,d in (("eye1",350000),("eye2",500000)):
                data[k]=reading(k,t-.012,(0,0),value/d)
            cue=session.cue()
            f=dict(frame(t,session.seq),targetDrawn=True,targetInView=True,actionReady=not cue["waitOpen"])
            if session.sound:f["audioAck"]=session.sound_id
            session.tick(f,t+.001)
            if session.sound:
                self.assertEqual(session.sound,"retry")
                times.append(t)
            if times and session.activity=="CLOSE_SLOW":break
        self.assertTrue(times)
        self.assertEqual(session.activity,"CLOSE_SLOW")
        self.assertFalse(session.exercise.both_open)
        self.assertFalse(session.exercise.proposed)


class Stabilization(TestCase):
    def setUp(self):
        self.runtime=PersonalRuntime()
        self.profile=dict(mapping=dict(left="eye1",right="eye2"),references=refs(),
                          gaze_contract=CLASSIC_CONTRACT,models={})
    def eye(self,t,a,b,skew=0):
        rows=dict(eye1=obs(t,a),eye2=obs(t+skew,b) if b is not None else None)
        return self.runtime.update(self.profile,{},rows,t+skew)
    def test_consensus_duplicate_and_osc(self):
        self.eye(1,10000,10000)
        out=self.eye(1.04,9550,9820)
        left,right=out["eyes"].values()
        self.assertNotEqual(left["raw_openness"],right["raw_openness"])
        self.assertAlmostEqual(left["openness"],right["openness"])
        self.assertEqual(out["eyes"],self.eye(1.04,9550,9820)["eyes"])
        v,k=ocular_snapshot(out)
        self.assertEqual(v["left_closure"],native_eyes(out,k)[CLOSURE])
    def test_wink_and_loss(self):
        self.eye(1,10000,10000)
        closed=self.eye(1.04,1000,10000)
        self.assertEqual([x["openness"] for x in closed["eyes"].values()],[0.,1.])
        self.assertEqual(native_eyes(closed,ocular_snapshot(closed)[1])[CLOSURE],0.)
        reopen=self.eye(1.08,10000,10000)
        self.assertEqual(reopen["eyes"]["left"]["openness"],1.)
        self.assertTrue(reopen["eyes"]["left"]["blink"])
        lost=self.eye(1.12,10000,None)
        self.assertIsNone(lost["eyes"]["right"]["openness"])
        self.assertNotIn("combined_lid",ocular_snapshot(lost)[1])
    def test_unpaired_eyes_keep_their_independent_values(self):
        out=self.eye(1,9780,9950,.09)
        for e in out["eyes"].values():self.assertEqual(e["raw_openness"],e["openness"])
    def test_small_motions_filtered_large_move_and_new_source_pass_immediately(self):
        fn=self.runtime._fixation
        fn("eye1",obs(1,10000),[0,0])
        v=fn("eye1",obs(1.04,10000),[.01,0])
        self.assertTrue(0<v[0]<.01)
        self.assertEqual(fn("eye1",obs(1.08,10000),[.65,0]),[.65,0])
        self.assertEqual(fn("eye1",obs(1.12,10000,gen=2),[.66,0]),[.66,0])

