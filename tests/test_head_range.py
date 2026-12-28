"""Fixed-target protocol regression. Inputs are synthetic, never HMD evidence."""
from unittest import TestCase
from unittest.mock import Mock
from collections import deque

from pandora.trinity.head_range import in_range, motion, pose_at, pose_motion, valid_range
from pandora.trinity.vr_session import Trial
from pandora.trinity.vr_calibration import local_direction
from test_jailbreak import refs
from test_trinity_vr import frame, point, turn_fixture, reading


class RangeTests(TestCase):
    def setUp(self):
        self.eyes={}
        self.s=Trial(lambda:self.eyes,lambda:("fixture",1,1),Mock())
        self.s.mode="sweep"
        self.s.exercise.refs=refs()
        self.s.exercise.confirmations=[dict(left="eye1",right="eye2")]*2
        self.now=30.

    def tick(self,turn=None,freeze=False,focus=True,extent=13.,missing=False):
        self.now+=.04
        f=frame(self.now,self.s.seq)
        if turn:turn_fixture(f,turn,self.s.sweep.elapsed,extent)
        f["focused"]=focus
        for k,side in (("eye1","left"),("eye2","right")):
            direction=(0.,0.) if freeze else local_direction(f,side)
            self.eyes[k]=reading(k,self.now-.018,direction,.12)
        if missing:self.eyes.pop("eye1")
        return self.s.tick(f,self.now+.001)

    def neutral(self):
        for _ in range(115):
            if self.s.activity!="FIX_POINT":break
            cue=self.tick()
            self.assertEqual((cue["x"],cue["y"],cue["meters"]),(0.,0.,1.5))
        self.assertEqual(self.s.activity,"TURN_UP")

    def test_head_only_wrong_way_and_bilateral_loss_never_certify(self):
        self.neutral()
        for _ in range(60):self.tick("TURN_UP",freeze=True)
        for _ in range(60):self.tick("TURN_DOWN")
        for _ in range(60):self.tick("TURN_UP",missing=True,freeze=True)
        self.assertEqual(self.s.activity,"TURN_UP")
        self.assertFalse(self.s.sweep.results["eye1"])
        self.assertFalse(valid_range(self.s.model.head_range))

    def test_monocular_range_cannot_train_missing_eye(self):
        self.neutral()
        for _ in range(100):
            if self.s.activity!="TURN_UP":break
            self.tick("TURN_UP",missing=True)
        self.assertEqual(self.s.activity,"RETURN_CENTER")
        self.assertEqual(self.s.attempt["criterion"],"single_eye_range_only")
        self.assertIn("down",self.s.sweep.results["eye2"])
        self.assertFalse(self.s.sweep.results["eye1"])
        self.assertFalse(any(self.s.model.anchors.values()))
        self.assertIsNone(self.s.candidate)

    def test_central_dropout_needs_actual_pupil_travel_on_turn(self):
        for _ in range(115):
            if self.s.activity!="FIX_POINT":break
            self.now+=.04
            for k in ("eye1","eye2"):
                self.eyes[k]=reading(k,self.now-.02,(0.,0.),.12)
                eye=self.eyes[k]
                eye["segmentation_raw"][eye["segmentation_raw"]==3]=2
                bg,sc,ir,pu=eye["raw_class_areas_px"]
                eye["raw_class_areas_px"]=(bg,sc,ir+pu,0)
            self.s.tick(frame(self.now,self.s.seq),self.now+.002)
        self.assertEqual(self.s.activity,"TURN_UP")
        self.assertEqual(self.s.sweep.records["FIX_POINT"]["eye1"],[])
        self.assertFalse(any(self.s.model.anchors.values()))
        self.assertIsNone(self.s.candidate)
        for _ in range(60):
            if self.s.activity!="TURN_UP":break
            self.tick("TURN_UP")
        self.assertEqual(self.s.activity,"RETURN_CENTER")
        self.assertGreater(self.s.sweep.results["eye1"]["down"]["progress_px"],0.)

    def test_moving_world_target_cannot_be_a_reference(self):
        self.neutral()
        self.now+=.04
        f=frame(self.now,self.s.seq)
        f["target"]["x"]=.05
        self.s.tick(f,self.now+.001)
        self.assertEqual(self.s.attempt["criterion"],"world_anchor_changed")
        self.assertFalse(self.s.sweep.results["eye1"])

    def test_variable_head_extent(self):
        extents=[]
        for angle in (8.,16.):
            self.setUp()
            self.neutral()
            for _ in range(60):
                if self.s.activity!="TURN_UP":break
                self.tick("TURN_UP",extent=angle)
            self.assertEqual(self.s.activity,"RETURN_CENTER")
            extents.append(self.s.sweep.results["eye1"]["down"]["extent"])
        self.assertGreater(extents[1],1.6*extents[0])

    def test_pause_interrupts_only_unfinished_motion(self):
        self.neutral()
        for _ in range(55):self.tick("TURN_UP")
        self.assertEqual(self.s.activity,"RETURN_CENTER")
        for _ in range(40):self.tick()
        self.assertEqual(self.s.activity,"TURN_DOWN")
        for _ in range(60):self.tick(focus=False)
        self.assertEqual(self.s.activity,"RETURN_CENTER")
        self.assertIn("down",self.s.sweep.results["eye1"])
        self.assertEqual(self.s.sweep.elapsed,0)
        self.s.commit.assert_not_called()

    def test_optional_vectors_and_shortest_arc(self):
        a,b=frame(1.),frame(1.04)
        b["head"]=point(.02,0.,0.)
        b["rotation"]["w"]=-1.
        a["headAcceleration"]=point(0,0,0)
        self.assertEqual(motion(a),{})
        a["hasHeadAcceleration"]=True
        self.assertIn("headAcceleration",motion(a))
        window=deque([a,b])
        p=pose_at(window,1.02)
        self.assertAlmostEqual(p["head"]["x"],.01)
        self.assertAlmostEqual(p["rotation"]["w"],1.)
        self.assertIsNone(pose_at(window,1.07))
        self.assertIsNone(pose_at([a,frame(1.09)],1.02))

    def test_opposite_turn_only_banks_the_measured_half_axis(self):
        self.s.sweep.todo=["TURN_LEFT","TURN_RIGHT","TURN_UP","TURN_DOWN"]
        for _ in range(115):
            if self.s.activity!="FIX_POINT":break
            self.tick()
        for _ in range(100):
            if self.s.activity!="TURN_LEFT":break
            self.tick("TURN_RIGHT")
        self.assertEqual(self.s.activity,"RETURN_CENTER")
        self.assertEqual(self.s.attempt["observed"],"TURN_RIGHT")
        self.assertEqual(self.s.sweep.todo,["TURN_LEFT","TURN_UP","TURN_DOWN"])
        for k in self.eyes:self.assertEqual(set(self.s.sweep.results[k]),{"left"})
        for _ in range(36):
            if self.s.activity!="RETURN_CENTER":break
            self.tick()
        self.assertEqual(self.s.cue()["text"],self.s.copy["TURN_OTHER"])
        for _ in range(62):self.tick("TURN_RIGHT")
        self.assertEqual(self.s.sweep.todo[0],"TURN_LEFT")
        for k in self.eyes:self.assertNotIn("right",self.s.sweep.results[k])
        self.s.commit.assert_not_called()

    def test_front_is_level_and_recenter_resets_collection(self):
        for i in range(85):
            self.now+=.04
            f=frame(self.now,self.s.seq)
            f.update(anchored=True,frontOrigin=point(0,0,0),frontRevision=1 if i<80 else 2,
                     frontRotation=dict(x=0,y=0,z=0,w=1))
            if i<20:turn_fixture(f,"TURN_LEFT",2.,26.)
            for k in ("eye1","eye2"):self.eyes[k]=reading(k,self.now-.018,(0.,0.),.12)
            cue=self.s.tick(f,self.now+.001)
            if i==2:self.assertGreater(abs(self.s.sweep.angles(f)[0]),25.)
        self.assertTrue(cue["align"])
        self.assertEqual(self.s.sweep.revision,2)
        self.assertLess(self.s.sweep.elapsed,.25)
        self.assertFalse(self.s.sweep.baseline)

    def test_tilted_world_reference_is_rejected(self):
        self.now+=.04
        f=frame(self.now,self.s.seq)
        f.update(anchored=True,frontOrigin=point(0,0,0),frontRevision=1,
                 frontRotation=dict(x=0,y=0,z=0,w=1),target=point(0,.25,1.48))
        self.s.tick(f,self.now+.001)
        self.assertEqual(self.s.attempt["criterion"],"invalid_anchor")
        self.assertFalse(self.s.sweep.baseline)

    def test_world_return_accounts_for_translation_and_angle_wrap(self):
        from pandora.trinity.head_range import target_offset
        f=frame(1)
        f.update(head=point(.15,0,0))
        self.assertAlmostEqual(target_offset(f)[0],5.71059,places=4)
        turn_fixture(f,"TURN_RIGHT",2.,179.)
        f.update(head=point(0,0,0),target=point(-.02618,0,-1.5))
        self.assertAlmostEqual(target_offset(f)[0],-2.,places=2)

    def test_reading_span_is_not_frame_jitter(self):
        from pandora.trinity.head_range import pupil_noise
        rows=[dict(t=i*.04,px=[200+40*(i//10),200+i%2]) for i in range(30)]
        self.assertEqual(pupil_noise(rows),2.)
        for i,r in enumerate(rows):r["px"][1]=200+18*(i%2)
        self.assertGreater(pupil_noise(rows),18)
        for i,r in enumerate(rows):r["t"]=i*.2
        self.assertGreater(pupil_noise(rows),40)

    def test_independent_limits_and_diagonal(self):
        limits=dict(up=.32,down=.59,left=.48,right=.77)
        self.assertAlmostEqual(in_range((0,-.73),limits)[1],-.32)
        self.assertAlmostEqual(in_range((0,.73),limits)[1],.59)
        x,y=in_range((-.72,-.68),limits)
        self.assertLessEqual((x/.48)**2+(y/.32)**2,1.00001)
        self.assertEqual(in_range((0,0),limits),(0,0))

    def test_provider_zero_is_not_stationary_if_pose_rotates(self):
        import math
        a,b=frame(1.),frame(1.04)
        turn_fixture(b,"TURN_RIGHT",1.2,extent=2.)
        b.update(head=point(.004,0.,0.),hasHeadAngularVelocity=True,headAngularVelocity=point(0,0,0))
        value=pose_motion(a,b)
        self.assertAlmostEqual(value["world_rad_s"][1],math.radians(50.))
        self.assertAlmostEqual(value["world_m_s"][0],.1)
        self.assertEqual(value["zero_while_moving"],["headAngularVelocity"])
        self.assertIsNone(pose_motion(a,frame(1.5)))
        b["rotation"]={k:-v for k,v in b["rotation"].items()}
        self.assertEqual(value,pose_motion(a,b))

