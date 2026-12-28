"""Deterministic tests for the two independent measurement paths."""
import json
import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import cv2
import numpy as np
from pandora.trinity import CLASSIC_CONTRACT,SEMANTIC_CONTRACT
from pandora.trinity.classic_roi import ClassicGate,settings,detect,reading as gaze
from pandora.trinity.ritnet_inference import prepare_eye,class_areas
from pandora.trinity.eye_dynamics import PersonalRuntime
from pandora.trinity.vr_calibration import vertical_consensus
from test_trinity_vr import reading
from test_jailbreak import refs,obs

LEFT=settings((65,65,175,145),20)
RIGHT=settings((390,70,175,145),20)


def frame():
    image=np.full((480,640,3),140,np.uint8)
    cv2.circle(image,(142,125),20,(12,12,12),-1)
    cv2.circle(image,(463,155),23,(16,16,16),-1)
    return image


def sample():
    s=reading("eye1",10.,(0.,0.),.12)
    s["classic_pupil"]=detect(frame(),LEFT,s["frame_id"],1,10.)
    s["classic_config"]=LEFT
    return s


class ClassicIsolation(unittest.TestCase):
    def test_source_and_tensor_unchanged(self):
        image=frame()
        original=image.copy()
        t,m=prepare_eye(image,aspect="preserve",output_dtype=np.float16)
        self.assertEqual(m,(0,0,640,480,0,170,400,300))
        for cfg,center in ((LEFT,(142.,125.)),(RIGHT,(463.,155.)),(settings(),None),
                           (settings(LEFT[0],5),None),(settings((0,0,641,480)),None)):
            value=detect(image,cfg,1,2,3.)
            self.assertEqual(value.get("center"),center)
            self.assertTrue(np.array_equal(image,original))
            self.assertEqual(prepare_eye(image,aspect="preserve",output_dtype=np.float16)[0].tobytes(),t.tobytes())

    def test_rotated_coordinates_and_roi_boundary(self):
        rotated=cv2.rotate(frame(),cv2.ROTATE_90_CLOCKWISE)
        cfg=settings((270,50,170,180))
        value=detect(rotated,cfg,3,2,6.)
        self.assertEqual(value["center"],(354.,142.))
        row=gaze(value,dict(id=3,generation=2,t=6.),cfg,(480,640))
        self.assertEqual(row["features"][:2],[354/480,142/640])
        self.assertFalse(detect(frame(),settings((142,70,120,125)),1,1,1.)["valid"])

    def test_classic_does_not_use_raw_center_or_iris(self):
        s=sample()
        s["segmentation_raw"][s["segmentation_raw"]>0]=1
        s["raw_class_areas_px"]=class_areas(s["segmentation_raw"])
        with patch("pandora.trinity.semantic_pupil.geometry",side_effect=AssertionError):
            report,row,lid,ok=ClassicGate().observe(s,10.01,None,verify_pixels=True)
        self.assertTrue(ok and row["valid"])
        self.assertEqual(row["features"][:2],[142/640,125/480])
        self.assertEqual(lid["area"],42000)
        self.assertEqual(lid["pupil"],0)
        self.assertNotIn("semantic_pupil",report)

    def test_lid_counts_survive_missing_stale_or_reconfigured_classic(self):
        s=sample()
        for change in (dict(classic_pupil=None),dict(classic_config=RIGHT),
                       *[dict(classic_pupil=dict(s["classic_pupil"],**v)) for v in
                         (dict(t=9.),dict(generation=8),dict(frame_id=0),dict(size=(480,640)))]):
            report,row,lid,ok=ClassicGate().observe(dict(s,**change),10.01,None,verify_pixels=True)
            self.assertTrue(ok and lid["pupil"]>0)
            self.assertFalse(row["valid"])
            self.assertIsNone(row["features"])
            self.assertFalse(report["gaze"])

    def test_blank_and_closed_never_grant_gaze(self):
        for n in (0,1000):
            s=sample()
            mask=s["segmentation_raw"]
            mask.fill(0)
            mask.flat[:n]=1
            s["raw_class_areas_px"]=class_areas(mask)
            _,row,lid,ok=ClassicGate().observe(s,10.01,refs()["eye1"],verify_pixels=True)
            self.assertTrue(ok)
            self.assertFalse(row["valid"])
            self.assertEqual(lid["area"],n)

    def test_pixel_recount_cannot_be_overridden_by_classic(self):
        s=sample()
        s["raw_class_areas_px"]=(307200,0,0,0)
        _,row,lid,ok=ClassicGate().observe(s,10.01,None,verify_pixels=True)
        self.assertFalse(ok)
        self.assertIsNone(row)
        self.assertIsNone(lid)

    def test_wrong_model_or_generation_does_not_supply_gaze(self):
        s=sample()
        _,row,lid,_=ClassicGate().observe(s,10.01,None)
        m=dict(mean=[0.]*6,scale=[1.]*6,weights=[[0.,0.]]*6,bias=[0.,0.])
        profile=dict(mapping=dict(left="eye1",right="eye2"),references=refs(),
                     models=dict(eye1=m),gaze_contract=CLASSIC_CONTRACT)
        def output(p,r):
            return PersonalRuntime().update(p,dict(eye1=r),dict(eye1=lid),10.01)["gaze"]
        self.assertIsNotNone(output(profile,row))
        self.assertIsNone(output(dict(profile,gaze_contract=SEMANTIC_CONTRACT),row))
        self.assertIsNone(output(profile,dict(row,kind="ritnet_pupil")))
        self.assertIsNone(output(profile,dict(row,generation=99)))

    def test_consensus_only_uses_common_vertical_offset_in_classic(self):
        probes=dict(center=dict(delta_y=-.19,observed_y=.19,requested_y=0.,spread_deg=.1),
                    up=dict(delta_y=-.12,observed_y=-.38,requested_y=-.50,spread_deg=.1))
        m=dict(bias=[0.,0.])
        self.assertAlmostEqual(vertical_consensus(m,probes,classic=True)[0]["bias"][1],-.12)
        self.assertAlmostEqual(vertical_consensus(m,probes)[0]["bias"][1],-.155)

    def test_legacy_and_new_profile_keys_are_disjoint(self):
        from pandora_legacy_v4_1_1 import PandoraApp
        a=SimpleNamespace(trinity_device=dict(id="dev",connected=True),camera_system="trinity",
                          active_eye_profile="default",eye_rotations=dict(eye1=0,eye2=0),
                          trinity_eye_sources=dict(left="eye1",right="eye2"))
        a._classic_context=lambda k:PandoraApp._classic_context(a,k)
        a.left_eye=SimpleNamespace(classic_context=a._classic_context("eye1"),classic_config=LEFT)
        a.right_eye=SimpleNamespace(classic_context=a._classic_context("eye2"),classic_config=RIGHT)
        key=PandoraApp.ocular_key(a)
        self.assertEqual(json.loads(key)[1],CLASSIC_CONTRACT)
        a.left_eye.classic_config=settings(LEFT[0],21)
        self.assertNotEqual(PandoraApp.ocular_key(a),key)
        a.left_eye.classic_config=settings()
        self.assertIsNone(PandoraApp.ocular_key(a))
        a.left_eye.classic_config=LEFT
        a.eye_rotations["eye1"]=90
        self.assertIsNone(PandoraApp.ocular_key(a))

