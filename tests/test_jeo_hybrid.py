import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from pandora.trinity.jeo_eye import GAZE_CONTRACT, JeoPupilDetector, draw_pupil, gaze_row, measure
from pandora.trinity.hybrid_eye import HybridEyeGate
from pandora.trinity.ocular_runtime import OcularRuntime, ocular_snapshot
from pandora.trinity.vr_calibration import vr_profile_ok
from test_trinity_vr import reading


class HybridTests(unittest.TestCase):
    def test_sparse_seed_matches_original_search_including_ties(self):
        rng=np.random.default_rng(14)
        for h,w in ((480,640),(640,480),(123,111),(16,30),(8,8)):
            size=min(max(8,round(min(w,h)*.12)),max(4,min(w,h)//3))
            margin=max(2,min(size,min(w,h)//6))
            stride=max(2,size//2)
            inner=max(1,size//4)
            for img in (rng.integers(0,256,(h,w),dtype=np.uint8),np.zeros((h,w),np.uint8)):
                positions=((x,y) for y in range(margin,max(margin+1,h-margin),stride)
                           for x in range(margin,max(margin+1,w-margin),stride))
                x,y=min(positions,key=lambda p:img[p[1]:p[1]+size:inner,p[0]:p[0]+size:inner].mean())
                self.assertEqual(JeoPupilDetector._darkest_area(img),
                                 ((x+min(w,x+size))//2,(y+min(h,y+size))//2))

    def test_rotated_capture_fans_out_same_storage_without_ui(self):
        from pandora_legacy_v4_1_1 import MouthMJPEGWorker, EyePanel
        transport=MouthMJPEGWorker()
        owner=SimpleNamespace(worker=transport,ritnet_enabled=True,ritnet_worker=Mock(),trinity_jeo=Mock())
        transport.frame_sink=lambda *args: EyePanel._submit_ritnet_frame(owner,*args)
        transport.set_eye_rotation(90)
        src=np.zeros((480,640,3),np.uint8)
        src[20,30]=255
        transport._publish_frame(src,observed_at=105.)
        a,b=[engine.submit.call_args for engine in (owner.ritnet_worker,owner.trinity_jeo)]
        self.assertIs(a.args[0],b.args[0])
        self.assertIs(a.args[0],transport.take_latest_frame())
        self.assertEqual(a.args[1:],(105.,1))
        self.assertEqual(a.args[1:],b.args[1:])
        self.assertEqual(a.kwargs,b.kwargs)
        self.assertEqual(a.kwargs["source_generation"],transport.source_generation)
        np.testing.assert_array_equal(a.args[0],cv2.rotate(src,cv2.ROTATE_90_CLOCKWISE))

    def test_ellipse_source_coordinates_and_loss_on_uniform_or_crease(self):
        src=np.full((480,640,3),175,np.uint8)
        cv2.ellipse(src,(300,220),(45,32),30,0,360,(22,22,22),-1)
        initial=src.copy()
        d=JeoPupilDetector()
        p=measure(d,src,12,5,2)
        self.assertTrue(p["valid"])
        np.testing.assert_allclose(p["center"],[300,220],atol=1)
        np.testing.assert_allclose(p["axes"],[90,64],atol=7)
        self.assertLess(abs(p["angle_deg"]-30),5)
        self.assertFalse(np.array_equal(draw_pupil(src,p),src))
        np.testing.assert_array_equal(src,initial)
        for frame in [np.full_like(src,40),np.full_like(src,100)]:
            if frame[0,0,0]==100:
                cv2.ellipse(frame,(320,245),(88,9),12,0,360,(3,3,3),-1)
            lost=measure(d,frame,12.04,6,2)
            self.assertFalse(lost["valid"])
            self.assertIsNone(lost["center"])
            self.assertIsNone(gaze_row(lost,2,12.05)["features"])
            self.assertIs(draw_pupil(frame,lost),frame)

    def test_independent_validity_and_current_generation(self):
        s=reading("eye1",100,(.1,.2),.12)
        gate=HybridEyeGate()
        r,g,l,_=gate.observe(s,100.01,None)
        self.assertTrue(r["lid"] and g["valid"])
        self.assertIsNone(l["features"])
        p=dict(s,ocular_geometry=None)
        p["segmentation_raw"]=None
        r,g,l,_=gate.observe(p,100.03,None)
        self.assertFalse(g["valid"]);self.assertIsNone(l)
        r,g,l,_=gate.observe(dict(s,jeo=None),100.04,None)
        self.assertFalse(r["gaze"]);self.assertTrue(l["lid_supported"])
        for sample in [dict(s,capture_generation=2),dict(s,rotation_clockwise=90),dict(s,stream_connected=False)]:
            self.assertIsNone(HybridEyeGate().observe(sample,100.01,None)[1])
        self.assertIsNone(gate.observe(s,100.21,None)[1])
        earlier=reading("eye1",99.99,(0,0),.12)
        self.assertIsNone(gate.observe(earlier,100.04,None)[1])

    def test_model_channels_and_legacy_osc_guard(self):
        model=dict(mean=[0.]*6,scale=[1.]*6,weights=[[0.,0.]]*6,bias=[.1,.2])
        profile=dict(gaze_contract=GAZE_CONTRACT,mapping=dict(left="eye2",right="eye1"),
                     models=dict(eye1=model,eye2=model))
        rows={k:HybridEyeGate().observe(reading(k,10,(0,0),.12),10.01,None)[1] for k in ("eye1","eye2")}
        runtime=OcularRuntime()
        out=runtime.update_hybrid(profile,rows,{},10.01)
        np.testing.assert_allclose(out["gaze"],[.1,.2])
        self.assertFalse("combined_lid" in ocular_snapshot(out)[1])
        mono=runtime.update_hybrid(profile,dict(rows,eye2=None),{},10.02)
        self.assertIsNone(mono["eyes"]["left"]["gaze"])
        self.assertIsNone(mono["gaze"])
        self.assertFalse(ocular_snapshot(mono)[1])
        self.assertIsNone(runtime.update_hybrid(profile,rows,{},10.3))
        self.assertIsNone(runtime.update_hybrid(dict(profile,gaze_contract="legacy"),rows,{},10.02))
        self.assertFalse(vr_profile_ok(dict(profile,gaze_contract="legacy")))

    def test_pose_join_uses_current_engine_frame_id(self):
        from test_trinity_vr import frame
        from pandora.trinity.vr_session import Trial
        stream={}
        trial=Trial(lambda:stream,lambda:("fixture",1,1),Mock())
        trial.mode="step"
        trial.model.index=next(i for i,s in enumerate(trial.model.steps) if s.kind=="fit")
        trial.model.mapping=dict(left="eye1",right="eye2")
        for i in range(23):
            t=30+i*.04
            for k in ("eye1","eye2"):
                stream[k]=reading(k,t,(0,0),.12)
                stream[k].update(ocular_geometry=None)
            trial.tick(frame(t,trial.seq),t+.001)
        for k in ("eye1","eye2"):
            record=trial.collected[k][-1]
            self.assertEqual(record["id"],stream[k]["jeo"]["frame_id"])
            self.assertEqual(record["engine"],"ritnet_pupil")
            self.assertEqual(record["areas"],stream[k]["raw_class_areas_px"])
            self.assertEqual(len(record["features"]),6)
            self.assertIsNone(record["opening"])

    def test_old_coefficients_can_be_preserved_but_never_activated_for_jeo(self):
        from test_trinity_astra import fill
        from pandora.trinity.ocular_calibration import Calibration, usable_profile
        classic=Calibration()
        for n in range(80):
            if classic.complete:break
            self.assertTrue(fill(classic,10+n*8))
        historical=classic.profile()
        self.assertTrue(usable_profile(historical))
        self.assertFalse(vr_profile_ok(historical))
        relabeled=dict(historical,gaze_contract=GAZE_CONTRACT)
        self.assertFalse(usable_profile(relabeled))

