"""All records below are simulated; no calibrated user is implied."""
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np
from pandora.trinity import GAZE_CONTRACT
from pandora.trinity.head_range import CONTRACT
from pandora.trinity.eye_dynamics import CAMERAS, Exercises, PersonalRuntime
from pandora.trinity.ocular_calibration import TARGETS
from pandora.trinity.semantic_pupil import SemanticGate, geometry, observation
from pandora.trinity.vr_calibration import VRCalibration, local_direction, ray, vr_profile_ok
from test_jailbreak import refs,obs
from test_trinity_vr import frame, point, reading


def route(skip):
    references=refs()
    for v in references.values():
        v.update(reopened=True,blink_count=2)
    mapping={"left":"eye1","right":"eye2"}
    m=VRCalibration()
    m.take_exercises(SimpleNamespace(refs=references,confirmations=[mapping,mapping],sequence=Exercises.sequence))
    directions=("left","right","up","down")
    evidence=dict(n=20,extent=.6,shift_px=14,turn_deg=12.,progress_px=8.)
    m.head_range=dict(contract=CONTRACT,distance_m=1.5,limits=dict.fromkeys(directions,.54),
                      eyes={k:dict.fromkeys(directions,evidence) for k in CAMERAS})
    while not m.complete:
        if m.index>26:raise AssertionError("unbounded")
        f=frame(1.)
        f["target"]=point(*(ray(m.step.target)*m.meters))
        for k,side in zip(CAMERAS,("left","right")):
            if skip(m,k):continue
            xy=local_direction(f,side)
            for i in range(25):
                m.rows[k].append(dict(kind="ritnet_pupil",t=1+i*.04,id=i,label=xy,q=.85,valid=True,
                    features=[.5+.11*xy[0],.45+.12*xy[1],.12,.09,.74,.94]))
        if not m.finish():return m
        m.restart_step()
    return m


class RawPupilTests(unittest.TestCase):
    def test_visible_nonelliptic_pupil_without_jeo(self):
        s=reading("eye1",1.,(0.,0.),.12)
        s.pop("jeo")
        raw=s["segmentation_raw"]
        raw[raw==3]=2
        cv2.fillPoly(raw,[np.array([(280,215),(346,230),(338,260),(299,269),(277,248)])],3)
        s["raw_class_areas_px"]=np.bincount(raw.ravel(),minlength=4).tolist()
        report,row,_,_=SemanticGate().observe(s,1.01,None)
        self.assertTrue(row["valid"])
        self.assertIsNone(report["jeo"])
        y,x=np.where(raw==3)
        np.testing.assert_allclose(row["features"][:2],[x.mean()/640,y.mean()/480])
        self.assertFalse(SemanticGate().observe(s,1.3,None)[0]["gaze"])

    def test_iris_alone_and_equal_islands_are_not_pupils(self):
        mask=np.full((480,640),2,np.uint8)
        self.assertIsNone(geometry(mask))
        mask[120:135,200:215]=3
        mask[120:135,305:320]=3
        self.assertEqual(geometry(mask)["reason"],"fragmented_pupil")
        mask[120:135,200:215]=2
        result=observation(geometry(mask),obs(1.,10000),dict(natural=dict(pupil=2000),closed=dict(pupil_hi=230)))
        self.assertFalse(result["valid"])

    def test_complete_monocular_calibration_never_learns_missing_eye(self):
        m=route(lambda m,k:k=="eye1")
        profile=json.loads(json.dumps(m.profile()))
        self.assertTrue(vr_profile_ok(profile))
        self.assertEqual(profile["gaze_mode"],"monocular")
        self.assertEqual(set(profile["models"]),{"eye2"})
        self.assertFalse(profile["perceptual_depth"])
        self.assertFalse(profile["binocular_angular"])
        self.assertIsNone(profile["binocular_error"])
        self.assertFalse(vr_profile_ok(dict(profile,gaze_contract=GAZE_CONTRACT)))
        broken=copy.deepcopy(profile)
        broken["final_eye"]["eye2"]["median_deg"]=15
        self.assertFalse(vr_profile_ok(broken))
        broken=copy.deepcopy(profile)
        broken["fit_points"]["eye2"]=[]
        self.assertFalse(vr_profile_ok(broken))
        row=dict(kind="ritnet_pupil",id=1000,t=1.,q=.9,valid=True,features=[.5,.45,.12,.09,.74,.94])
        run=PersonalRuntime()
        result=run.update(profile,dict.fromkeys(CAMERAS,row),dict.fromkeys(CAMERAS,obs(1.,10000)),1.)
        self.assertEqual(result["mode"],"monocular_right")
        self.assertIsNone(result["eyes"]["left"]["measured_gaze"])
        self.assertIsNone(run.update(profile,dict(eye1=row),dict(eye1=obs(1.,10000)),1.)["gaze"])

    def test_missing_upper_anchor_preserves_binocular_holdouts(self):
        m=route(lambda m,k:k=="eye1" and m.index==3)
        p=m.profile()
        self.assertTrue(vr_profile_ok(p))
        self.assertEqual(p["gaze_mode"],"binocular")
        self.assertNotIn(TARGETS[3],p["fit_points"]["eye1"])
        self.assertIn(TARGETS[3],p["fit_points"]["eye2"])

    def test_failure_of_both_holds_the_phase(self):
        m=route(lambda m,k:m.step.kind=="check")
        self.assertFalse(m.complete)
        self.assertIsNone(m.profile())
        self.assertEqual(m.step.kind,"check")

    def test_failed_holdout_never_supplies_that_eyes_model(self):
        p=route(lambda m,k:k=="eye2" and m.step.kind=="check").profile()
        self.assertTrue(vr_profile_ok(p))
        self.assertEqual(set(p["models"]),{"eye1"})

