"""Offline negative controls and deterministic alignment tests. No live camera."""
import unittest
from copy import deepcopy
from unittest.mock import Mock
from test_jailbreak import fixture, drive, obs
from test_trinity_vr import reading
from test_ritnet_pupil_route import route
from pandora.trinity.eye_dynamics import CAMERAS,CLOSED_PAIRS
from pandora.trinity.semantic_pupil import SemanticGate
from pandora.trinity.vr_calibration import vertical_consensus
from tools.quest_take import RecordingExercises, LivePixels
import cv2
import numpy as np


class PixelTests(unittest.TestCase):
    def test_require_measured_mask_not_metadata(self):
        s=reading("eye1",2,(0,0),.12)
        old=s["raw_class_areas_px"]
        s["raw_class_areas_px"]=(306200,1000,0,0)
        gate=SemanticGate()
        report,g,lid,ok=gate.observe(s,2.01,None,verify_pixels=True)
        self.assertFalse(ok)
        self.assertIsNone(lid)
        self.assertEqual(report["reason"],"raw_pixel_count_mismatch")
        s["raw_class_areas_px"]=old
        self.assertEqual(gate.observe(s,2.02,None,verify_pixels=True)[2]["area"],42000)

    def test_asymmetric_residuals_with_no_wall_clock_progress(self):
        e=fixture("CLOSE_SLOW")
        def push(i,a,b):
            return e.feed({k:obs(4+i*.035,v) for k,v in zip(CAMERAS,(a,b))},
                          dict.fromkeys(CAMERAS,True),0.)
        valid=[(10000,10000)]*8+[(8200,8600),(5900,5100),(3300,2900)]+[(1400,700)]*CLOSED_PAIRS
        for i,pair in enumerate(valid):
            status=push(i,*pair)
            if status:break
        self.assertEqual(status,"next")
        self.assertEqual(e.name,"REOPEN")
        self.assertEqual(e.records["5"]["status"],"pending_reopen")
        self.assertNotIn("reopened",e.refs["eye1"])
        self.assertEqual(e.records["closure_pixels"]["eye2"]["plateau_px"],700)
        for j in range(10):result=push(i+j+1,10000,10000)
        self.assertEqual(result,"next")
        self.assertTrue(all(ref["reopened"] for ref in e.refs.values()))
        self.assertEqual(e.records["5"]["status"],"confirmed_by_reopen")

    def test_small_fluctuation_then_blank_is_not_a_closure(self):
        e=fixture("CLOSE_SLOW")
        self.assertEqual(drive(e,[(10000,10000)]*8+[(9100,8900)]*10+[(0,0)]*260),"retry")
        self.assertFalse(e.proposed)

    def test_repeated_frame_never_fills_plateau(self):
        e=fixture("CLOSE_SLOW")
        drive(e,[(10000,10000)]*8+[(7000,6000)]*5)
        for _ in range(90):
            self.assertIsNone(e.feed({k:obs(10.54,1200) for k in CAMERAS},dict.fromkeys(CAMERAS,True),.05))
        self.assertFalse(e.proposed)

    def test_bilateral_blink_dropout_or_single_eye_is_not_sustained(self):
        for values in ([(403,2288)]*3+[(10000,10000)]*260,
                       [(0,0)]*260,[(1000,10000)]*260,[(5200,5100)]*260):
            e=fixture("CLOSE_SLOW")
            initial=[(10000,10000)]*6
            if values[0]!=(0,0):initial+=[(7900,8000),(6800,6800)]
            self.assertEqual(drive(e,initial+values),"retry")
            self.assertFalse(e.proposed)

    def test_recorder_drops_old_generation(self):
        rec=RecordingExercises()
        for i in range(4):
            t=10+i*.04
            rows={k:dict(obs(t,10000,1+int(i==3)),pupil=3000,iris=2000) for k in CAMERAS}
            result=rec.feed("RELAX",rows,t,t+.01,.04)
        self.assertEqual(result,"source_changed")

    def test_counter_reads_oriented_mask(self):
        live=object.__new__(LivePixels)
        live.rows={}
        live.rotations={"eye1":90}
        live.engine=Mock()
        frame=np.zeros((480,640,3),np.uint8)
        jpeg=cv2.imencode(".jpg",frame)[1].tobytes()
        mask=np.zeros((640,480),np.uint8)
        for idx in (1,2,3):mask[idx*10:idx*10+10,:100*idx]=idx
        live.engine.infer.return_value=dict(raw_mask=mask,raw_class_areas=[301200,1000,2000,3000])
        live.measure("eye1",(1,20,2.,jpeg))
        self.assertEqual(live.engine.infer.call_args.args[0].shape,(640,480,3))
        self.assertEqual(live.rows["eye1"]["area"],6000)
        self.assertEqual(live.rows["eye1"]["pupil"],3000)


class VerticalTests(unittest.TestCase):
    def test_consensus_is_bounded_and_independent(self):
        raw=dict(bias=[.12,.2])
        probes=dict(center=dict(delta_y=.03,observed_y=0.,requested_y=.03),
                    up=dict(delta_y=.13,observed_y=-.55,requested_y=-.42),
                    down=dict(delta_y=.2,observed_y=.37,requested_y=.57))
        snapshot=deepcopy(raw)
        model,info=vertical_consensus(raw,probes)
        self.assertEqual(raw,snapshot)
        self.assertEqual(model["bias"],[.12,.33])
        self.assertEqual(info["method"],"three_vertical_fixations")
        probes["down"]["observed_y"]=0.
        self.assertAlmostEqual(vertical_consensus(raw,probes)[0]["bias"][1],.23)
        probes.pop("up")
        self.assertAlmostEqual(vertical_consensus(raw,probes)[0]["bias"][1],.23)
        probes.pop("center")
        self.assertIsNone(vertical_consensus(raw,probes))

    def test_optional_probes_cannot_replace_a_holdout(self):
        m=route(lambda m,k:m.step.kind=="align_up")
        self.assertTrue(m.complete)
        self.assertTrue(all(a["method"]=="center_only" for a in m.vertical_alignment.values()))
        self.assertTrue(all(len(m.checked[k])==3 for k in CAMERAS))
        m=route(lambda m,k:m.step.kind=="check_pair")
        self.assertFalse(m.complete)
        self.assertIsNone(m.profile())

    def test_full_triplet_before_validation(self):
        m=route(lambda m,k:False)
        self.assertTrue(m.complete)
        self.assertTrue(all(r["method"]=="three_vertical_fixations" for r in m.vertical_alignment.values()))
        self.assertTrue(all(len(m.checked[k])==3 for k in CAMERAS))

