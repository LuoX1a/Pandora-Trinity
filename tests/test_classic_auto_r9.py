"""Controlled gate and widget tests, separate from the real recording audit."""
import os
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

import cv2
import numpy as np

from pandora.trinity.classic_auto import (AutoEye, AutoSession, choose_threshold,
    envelope, full_frame, probe, visible_box)
from pandora.trinity.classic_roi import detect, settings
from pandora.trinity.ritnet_inference import prepare_eye
from pandora.trinity.vr_session import Trial
from test_trinity_vr import frame,reading

SIZE=(640,480)
REF={"natural":{"value":40000,"lo":32000,"hi":48000},"closed":{"value":3000}}


def observe(eye, stage, n, intensity=12, generation=1, pupil=(320,240), wrong=False):
    img=np.full((480,640),140,np.uint8)
    raw=np.zeros_like(img)
    raw[170:310,170:470]=1
    cv2.circle(img,pupil,22,intensity,-1)
    cv2.circle(raw,(320,240),42,2,-1)
    t=n*.04
    cfg=eye.config or full_frame(SIZE)
    c=detect(img,cfg,n,generation,t)
    stats=probe(img,raw,c,stage)
    sample=dict(classic_config=cfg,classic_probe=stats,frame_size_px=SIZE)
    lid=dict(id=n+int(wrong),generation=generation,t=t,area=42000,iris=5500,pupil=0)
    return eye.observe(stage,sample,lid,REF)


def ready():
    eye=AutoEye()
    for n in range(20):
        assert observe(eye,"RELAX",n)
    eye.natural(SIZE,REF["natural"])
    return eye


class AutoTests(unittest.TestCase):
    def test_box_uses_all_classes_and_rejects_isolated_pixels(self):
        raw=np.zeros((480,640),np.uint8)
        raw[185:305,140:500]=1
        raw[190:290,220:420]=2
        raw[210:270,280:360]=3
        box=visible_box(raw)
        raw[4,5]=2
        self.assertLessEqual(max(abs(x-y) for x,y in zip(visible_box(raw),box)),1)
        roi=envelope([box]*20,SIZE)
        self.assertLess(roi[0],140)
        self.assertGreater(roi[0]+roi[2],500)
        self.assertLess(roi[1],185)
        self.assertGreater(roi[1]+roi[3],305)
        self.assertIsNone(visible_box(np.zeros_like(raw)))
        self.assertIsNone(envelope([box]*19,SIZE))

    def test_rotation_and_clipping(self):
        size=(480,640)
        roi=envelope([(5,449,20,592)]*20,size)
        self.assertEqual(roi,(0,0,*size))
        self.assertEqual(full_frame(size),(roi,20))

    def test_duplicates_dropped_stale_generation_resets_history(self):
        eye=AutoEye()
        self.assertFalse(observe(eye,"RELAX",1,wrong=True))
        self.assertTrue(observe(eye,"RELAX",1))
        self.assertFalse(observe(eye,"RELAX",1))
        for n in range(2,20):observe(eye,"RELAX",n)
        observe(eye,"RELAX",20,generation=2)
        self.assertEqual(len(eye.open),1)
        self.assertEqual(eye.natural(SIZE,REF["natural"]),full_frame(SIZE))
        self.assertEqual(eye.reason,"wide_fallback")

    def test_probes_do_not_modify_tensor_frame_or_mask(self):
        img=np.full((480,640,3),116,np.uint8)
        raw=np.zeros((480,640),np.uint8)
        raw[100:385,230:410]=1
        before=img.copy(),raw.copy(),prepare_eye(img,aspect="preserve",output_dtype=np.float16)[0]
        c=detect(img,full_frame(SIZE),1,1,1.)
        self.assertIsNone(probe(img,raw,c,"fit"))
        probe(img,raw,c,"TURN_LEFT")
        self.assertTrue(np.array_equal(img,before[0]))
        self.assertTrue(np.array_equal(raw,before[1]))
        self.assertTrue(np.array_equal(before[2],prepare_eye(img,aspect="preserve",output_dtype=np.float16)[0]))

    def test_one_bad_turn_is_not_enough(self):
        eye=ready()
        for n in range(20,40):observe(eye,"TURN_LEFT",n,intensity=22)
        for n in range(40,60):observe(eye,"TURN_RIGHT",n,intensity=12)
        self.assertEqual(eye.freeze()[1],20)

    def test_two_independent_turns_and_frozen_threshold(self):
        eye=ready()
        for n in range(20,60):observe(eye,"TURN_LEFT" if n<40 else "TURN_RIGHT",n,intensity=22)
        self.assertEqual(eye.freeze()[1],24)
        self.assertFalse(observe(eye,"RELAX",61,intensity=12))
        self.assertEqual(eye.freeze()[1],24)
        self.assertTrue(eye.locked)

    def test_recovery_on_severe_central_loss_only(self):
        eye=ready()
        for n in range(20,43):observe(eye,"FIX_POINT",n,intensity=22)
        self.assertEqual(eye.initial_rescue()[1],20)
        observe(eye,"FIX_POINT",43,intensity=22)
        self.assertEqual(eye.initial_rescue()[1],24)
        self.assertEqual(eye.freeze()[1],24)

    def test_supported_reduction_without_center_drift(self):
        good=(320,240,.8)
        group=[{16:good,20:good if j<3 else None,24:None} for j in range(10)]
        self.assertEqual(choose_threshold([group,group]),16)
        off=[dict(x) for x in group]
        for s in off:s[16]=(350,260,.75)
        self.assertEqual(choose_threshold([off,off]),20)
        self.assertEqual(choose_threshold([group[:7],group[:7]]),20)

    def test_no_automatic_rescue_from_remote_dark_spot(self):
        eye=ready()
        for n in range(20,60):
            observe(eye,"TURN_UP" if n<40 else "TURN_DOWN",n,22,pupil=(320,145))
        self.assertEqual(eye.freeze()[1],20)

    def test_bootstrap_requires_real_surface_without_blob(self):
        for enabled in (False, True):
            eyes={}
            s=Trial(lambda:eyes,lambda:("a",1,1),Mock(),classic=True)
            if enabled:s.auto=AutoSession(("eye2",),Mock())
            for i in range(25):
                t=30+i*.04
                for k in ("eye1","eye2"):
                    eyes[k]=reading(k,t-.015,(0.,0.),.12)
                    eyes[k].pop("jeo")
                    eyes[k].update(classic_config=full_frame(SIZE),classic_pupil=None)
                s.tick(frame(t,s.seq),t+.003)
            self.assertEqual(s.mode,"exercise" if enabled else "prepare")

    def test_device_rebind_must_not_bypass_identity(self):
        s=Trial(Mock(),lambda:("other",1,1),Mock(),classic=True)
        s.bound=s.generations=("start",1,1)
        s.auto=AutoSession(("eye1",),Mock())
        self.assertFalse(s.configure_auto("done",{}))
        s.auto.apply.assert_not_called()


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_advanced_only_manual_and_independent_restore(self):
        from pandora_legacy_v4_1_1 import EyePanel,PandoraApp
        left,right=EyePanel("OJO IZQUIERDO"),EyePanel("OJO DERECHO")
        owner=SimpleNamespace(left_eye=left,right_eye=right,camera_system="trinity",
            active_eye_profile="demo",trinity_device={"id":"test","connected":True},
            eye_rotations={"eye1":0,"eye2":90},trinity_eye_sources={"left":"eye1","right":"eye2"},
            classic_profiles={},classic_auto_profiles={},classic_manual_contexts=set(),
            mark_state_dirty=Mock(),ocular_runtime=Mock(),observatory=None)
        for method in ("_classic_context","_remember_classic","_classic_mode_changed",
                       "_automatic_eyes","apply_eye_rotations","ocular_key","_apply_trial_classic"):
            setattr(owner,method,getattr(PandoraApp,method).__get__(owner))
        for eye in (left,right):
            eye.set_ritnet_mode(True)
            eye.classic_mode_changed.connect(lambda active,eye=eye:owner._classic_mode_changed(eye,active))
            eye.classic_changed.connect(lambda eye=eye:owner._remember_classic(eye))
        key=owner._classic_context("eye1")
        manual=settings((102,82,350,220),22)
        owner.classic_profiles[key]=manual
        owner.apply_eye_rotations()
        self.assertTrue(owner.ocular_key())
        self.assertEqual(left.classic_config,full_frame(SIZE))
        self.assertEqual(right.classic_config,full_frame((480,640)))
        self.assertTrue(left.classic_controls.isHidden())
        self.assertFalse(left.classic_preview.roi_editable)
        left.classic_advanced=True
        left.refresh_classic_controls()
        self.assertFalse(left.classic_controls.isHidden())
        self.assertTrue(left.classic_slider.isHidden())
        left.classic_auto.setChecked(False)
        self.assertEqual(left.classic_config,manual)
        self.assertFalse(left.classic_slider.isHidden())
        self.assertTrue(left.classic_preview.roi_editable)
        left.classic_slider.setValue(28)
        self.assertEqual(owner.classic_profiles[key][1],28)
        self.assertEqual(set(owner._automatic_eyes()),{"eye2"})
        left.classic_auto.setChecked(True)
        self.assertEqual(left.classic_config[1],20)
        self.assertTrue(owner._apply_trial_classic({"eye1":manual,"eye2":right.classic_config}))
        self.assertEqual(owner.classic_auto_profiles,{})
        owner.apply_eye_rotations()
        self.assertEqual(left.classic_config,full_frame(SIZE))
        self.assertEqual(owner.classic_profiles[key][1],28)
        left.set_ritnet_mode(False)
        right.set_ritnet_mode(False)
        self.assertTrue(left.classic_controls.isHidden())
        self.assertFalse(left.classic_preview.roi_editable)

