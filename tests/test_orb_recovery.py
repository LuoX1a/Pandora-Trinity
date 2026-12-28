"""Fix 15. Protocol fixtures for a lost fixation, without real profile I/O."""
from unittest import TestCase
from unittest.mock import Mock

import numpy as np

from pandora.trinity.ocular_calibration import CAMERAS, TARGETS, CHECKS
from pandora.trinity.vr_calibration import local_direction, ray, vr_profile_ok
from pandora.trinity.vr_session import Trial
from test_jailbreak import refs
from test_trinity_vr import frame, reading, point


class OrbRecoveryTests(TestCase):
    def setUp(self):
        self.t=100.
        self.eyes={}
        self.s=Trial(lambda:self.eyes,lambda:("user",1,1),Mock())
        self.s.mode="step"
        self.s.model.index=3
        self.s.model.mapping=dict(left="eye1",right="eye2")
        self.s.model.refs=refs()

    def send(self,left=True,right=True,focus=True,freeze=False):
        self.t+=.04
        s=self.s
        f=frame(self.t,s.seq)
        f["focused"]=focus
        cue=s.cue()
        if cue["meters"]:
            f["target"]=point(*(ray((cue["x"],cue["y"]))*cue["meters"]))
        if not freeze:
            for k,side,ok in zip(CAMERAS,("left","right"),(left,right)):
                eye=reading(k,self.t-.015,local_direction(f,side),.12)
                if not ok:
                    eye["segmentation_raw"][eye["segmentation_raw"]==3]=2
                    bg,sc,ir,pu=eye["raw_class_areas_px"]
                    eye["raw_class_areas_px"]=(bg,sc,ir+pu,0)
                self.eyes[k]=eye
        self.last=f
        return s.tick(f,self.t+.001)

    def until_change(self,**kwargs):
        before=self.s.seq
        for _ in range(450):
            self.send(**kwargs)
            if self.s.seq!=before or self.s.suspended:
                return
        self.fail(self.s.activity)

    def test_lost_upper_ray_only_repairs_the_missing_eye_at_true_pose(self):
        s=self.s
        self.until_change(left=False)
        self.assertEqual(s.activity,"RELAX")
        self.assertEqual(s.model.pending,{"eye1"})
        self.assertGreaterEqual(s.attempt["rejected"]["eye1"]["no_pupil"],7)
        self.assertEqual(s.attempt["accepted"],["eye2"])
        peer=s.records["3"]["eyes"]["eye2"]
        self.assertFalse(any(s.model.rows.values()))
        self.until_change()
        self.assertEqual(s.presented_target(),TARGETS[3])
        self.until_change(left=False)
        self.until_change()
        self.assertAlmostEqual(s.cue()["y"],TARGETS[3][1]*.82)
        self.assertEqual(s.cue()["meters"],1.5)
        self.until_change(right=False)
        self.assertEqual(s.model.index,4)
        self.assertEqual(s.presented_target(),TARGETS[4])
        self.assertIs(peer,s.records["3"]["eyes"]["eye2"])
        np.testing.assert_allclose(s.model.labels["eye1"][TARGETS[3]],local_direction(self.last,"left"))
        self.assertAlmostEqual(s.model.labels["eye2"][TARGETS[3]][1],TARGETS[3][1])
        self.assertFalse(vr_profile_ok(s.candidate))

    def test_focus_stale_and_repeated_frames_cannot_end_recovery(self):
        self.until_change(left=False)
        for _ in range(110):
            self.send(focus=False)
        self.assertEqual(self.s.remaining,3.)
        self.send()
        self.until_change(freeze=True)
        self.assertEqual(self.s.activity,"LOST_TRACKING")
        self.assertGreater(self.s.cue()["readSeconds"],0)
        self.assertEqual(self.s.cue()["meters"],1.5)
        self.until_change()
        self.assertEqual(self.s.activity,"fit")
        self.assertFalse(any(self.s.model.rows.values()))

    def test_four_failures_stop_then_resume_without_profile_or_lost_peer(self):
        s=self.s
        for attempt in range(4):
            self.until_change(left=False)
            if attempt<3:
                self.until_change()
        self.assertEqual(s.activity,"FAILED")
        self.until_change()
        self.assertTrue(s.suspended)
        self.assertEqual(self.send()["mode"],"exit")
        self.assertIsNone(s.candidate)
        s.commit.assert_not_called()
        s.resume_spatial()
        self.assertFalse(s.suspended)
        self.assertEqual(s.model.pending,{"eye1"})
        self.assertEqual(s.model.index,3)
        self.until_change()
        self.until_change()
        self.assertEqual(s.model.index,4)
        self.assertEqual(s.point_misses,0)

    def test_tracking_absent_cannot_cause_infinite_retries(self):
        self.until_change(left=False)
        self.until_change(left=False)
        self.assertEqual(self.s.activity,"LOST_TRACKING")
        self.until_change(left=False)
        self.assertEqual(self.s.activity,"FAILED")
        self.assertEqual(self.s.model.index,3)
        self.assertEqual(self.s.point_misses,1)
        self.s.commit.assert_not_called()

    def test_holdouts_are_never_scaled_and_repairs_are_bounded(self):
        s=self.s
        s.point_misses=3
        for i,step in enumerate(s.model.steps):
            s.model.index=i
            if step.kind!="fit":
                self.assertEqual(s.presented_target(),step.target)
        self.assertTrue(s.model.request_repair("eye1",TARGETS[:1]))
        self.assertTrue(s.model.request_repair("eye1",TARGETS[:1]))
        length=len(s.model.steps)
        self.assertFalse(s.model.request_repair("eye1",TARGETS[:1]))
        self.assertTrue(s.model.repair_limit)
        self.assertEqual(length,len(s.model.steps))
        self.assertEqual([p.target for p in s.model.steps[-3:]],list(CHECKS))

