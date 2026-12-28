"""Regression comparisons against Pandora_RITNet_Lab/engine.py (v0.2)."""
import sys
import unittest
from pathlib import Path
import cv2
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pandora.trinity.ritnet_inference import prepare_eye,decode_eye_mask

class LabPreprocessingTests(unittest.TestCase):
    def test_opacity_slider_is_wired_to_both_eyes(self):
        source=(ROOT/'pandora_legacy_v4_1_1.py').read_text(encoding='utf-8')
        self.assertIn('self.ritnet_opacity_slider.valueChanged.connect(self.set_ritnet_opacity)',source)
        self.assertIn('eye.ritnet_overlay_opacity = alpha',source)
        self.assertNotIn('self.ritnet_opacity_slider.setEnabled(False)',source)

    def test_lab_reference_gray_gamma_clahe_normalization(self):
        rng=np.random.default_rng(2190)
        frame=rng.integers(0,256,(120,200,3),dtype=np.uint8)
        actual,m=prepare_eye(frame,aspect="stretch")
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        scaled=cv2.resize(gray,(400,640),interpolation=cv2.INTER_LINEAR)
        lut=np.clip(255*(np.linspace(0,1,256)**0.8),0,255).astype(np.uint8)
        expected=cv2.createCLAHE(clipLimit=1.5,tileGridSize=(8,8)).apply(cv2.LUT(scaled,lut))
        expected=expected.astype(np.float32)/127.5-1
        np.testing.assert_array_equal(actual[0,0],expected)
        self.assertEqual(m,(0,0,200,120,0,0,400,640))

    def test_production_defaults_to_centered_letterbox(self):
        frame=np.zeros((480,640,3),dtype=np.uint8)
        _,m=prepare_eye(frame)
        self.assertEqual(m[4:],(0,170,400,300))
        mask=np.full((1,4,640,400),-5,dtype=np.float32)
        mask[:,0]=0
        mask[:,3,180:200,100:150]=8
        decoded=decode_eye_mask(mask,m)
        self.assertEqual(decoded.shape,(480,640))
        self.assertTrue((decoded==3).any())

    def test_roi_restores_camera_geometry(self):
        frame=np.zeros((480,640,3),dtype=np.uint8)
        _,m=prepare_eye(frame,(160,100,320,240))
        logits=np.zeros((1,4,640,400),dtype=np.float32)
        ox,oy,nw,nh=m[4:]
        logits[:,3,oy+nh//4:oy+nh//2,ox+nw//4:ox+nw//2]=1
        decoded=decode_eye_mask(logits,m)
        self.assertEqual(decoded.shape,(240,320))
        self.assertTrue(np.all(decoded[0,:]==0))
        self.assertTrue(np.any(decoded==3))

if __name__=='__main__':unittest.main()
