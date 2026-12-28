"""Offline neural contracts: fake inference only; no hardware or ONNX Runtime required."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pandora.tracking.providers.babble_205_provider import Babble205MouthProvider, BABBLE_205_NAMES
from pandora.trinity.ritnet_inference import prepare_eye, decode_eye_mask, mask_measurements


class BabbleContractTests(unittest.TestCase):
    def test_45_channels_from_upstream(self):
        self.assertEqual(len(BABBLE_205_NAMES), 45)
        self.assertEqual(BABBLE_205_NAMES[4], 'JawOpen')
        self.assertEqual(BABBLE_205_NAMES[33], 'TongueOut')
        self.assertEqual(BABBLE_205_NAMES[-1], 'TongueTwistRight')
        self.assertEqual(len(set(BABBLE_205_NAMES)), 45)

    def test_input_preserves_shape_and_normalization(self):
        frame=np.full((480, 640, 3), 128, dtype=np.uint8)
        arr, roi = Babble205MouthProvider.prepare_input(frame, (20,30,500,300))
        self.assertEqual(arr.shape, (1,1,256,256))
        self.assertEqual(arr.dtype, np.float32)
        self.assertAlmostEqual(float(arr[0,0,0,0]), 128/255, places=5)
        self.assertEqual(roi, (20,30,500,300))

    def test_clamp_and_reject_invalid_model_output(self):
        x=np.linspace(-0.5,1.5,45,dtype=np.float32)
        y=Babble205MouthProvider.decode_output([x])
        self.assertEqual(y.shape, (45,))
        self.assertEqual(y[0], 0.0)
        self.assertEqual(y[-1],1.0)
        with self.assertRaises(ValueError): Babble205MouthProvider.decode_output(np.ones(32))
        with self.assertRaises(ValueError): Babble205MouthProvider.decode_output(np.full(45,np.nan))

    def test_fake_inference_passes_exact_order(self):
        provider=Babble205MouthProvider(initialize=False)
        class Session:
            def run(self, names, inputs):
                return [np.arange(45,dtype=np.float32)[None,:]/45]
        provider._session=Session()
        provider._input_name='image'
        provider._output_name='output'
        face=provider.process_frame(np.zeros((480,640,3),dtype=np.uint8),(0,0,640,480))
        self.assertTrue(face.available)
        self.assertTrue(face.detected)
        self.assertEqual(len(face.raw['unified_expressions']),45)
        self.assertAlmostEqual(face.raw['unified_expressions']['JawOpen'],4/45)
        self.assertAlmostEqual(face.raw['unified_expressions']['TongueOut'],33/45)

class RITNetContractTests(unittest.TestCase):
    def test_runtime_input_and_mask_cover_the_full_frame(self):
        from types import SimpleNamespace
        from pandora.trinity.ritnet_inference import RITNetONNXEngine
        engine = RITNetONNXEngine.__new__(RITNetONNXEngine)
        engine.input_name = 'image'
        engine.output_name = 'logits'
        engine.input_type = 'tensor(float16)'
        engine.providers = ('CUDAExecutionProvider',)
        frame = np.random.default_rng(13).integers(0, 255, (480, 640, 3), dtype=np.uint8)
        logits = np.zeros((1, 4, 640, 400), dtype=np.float16)
        logits[0, 1, :320, :200] = 1
        logits[0, 2, :320, 200:] = 1
        logits[0, 3, 320:, :200] = 1
        calls = []
        engine.session = SimpleNamespace(run=lambda outputs, inputs: calls.append(inputs['image']) or [logits])
        result = engine.infer(frame)
        reference, _ = prepare_eye(frame, (0, 0, 640, 480))
        np.testing.assert_array_equal(calls[0], reference.astype(np.float16))
        self.assertEqual(result['roi'], (0, 0, 640, 480))
        self.assertEqual(result['raw_class_areas'], (76800,) * 4)
        raw = result['raw_mask']
        self.assertEqual((raw[0, 0], raw[0, -1], raw[-1, 0], raw[-1, -1]), (1, 2, 3, 0))

    def test_lab_default_stretch_matches_model_contract(self):
        frame=np.zeros((480,640,3),dtype=np.uint8)
        tensor, geom = prepare_eye(frame,(0,0,640,480),aspect="stretch")
        self.assertEqual(tensor.shape,(1,1,640,400))
        self.assertEqual(tensor.dtype,np.float32)
        _,_,rw,rh,ox,oy,nw,nh=geom
        self.assertEqual((nw,nh),(400,640))
        self.assertEqual((ox,oy),(0,0))
        self.assertTrue(np.isfinite(tensor).all())
        self.assertGreaterEqual(float(tensor.min()),-1.01)
        self.assertLessEqual(float(tensor.max()),1.01)

    def test_model_to_camera_mask_and_raw_aperture(self):
        f=np.zeros((480,640,3),dtype=np.uint8)
        _,g=prepare_eye(f,(100,80,320,240))
        logits=np.zeros((1,4,640,400),dtype=np.float32)
        logits[:,0]=0.1
        # Exact class 1, 2, 3 evidence, no inferred calibration.
        _,_,rw,rh,ox,oy,nw,nh=g
        logits[0,1,oy+20:oy+200,ox+40:ox+300]=5
        logits[0,2,oy+75:oy+145,ox+130:ox+220]=7
        logits[0,3,oy+92:oy+130,ox+156:ox+193]=9
        mask=decode_eye_mask(logits,g)
        self.assertEqual(mask.shape,(rh,rw))
        out=mask_measurements(mask,g,f.shape)
        self.assertTrue(out['valid'])
        self.assertEqual(out['blink_state'],'uncalibrated')
        self.assertGreater(out['raw_aperture_fraction'],0.0)
        self.assertIsNotNone(out['pupil_frame'])

    def test_no_false_validity_on_undetected_pupil(self):
        f=np.zeros((480,640,3),dtype=np.uint8)
        mask=np.zeros((480,640),dtype=np.uint8)
        result=mask_measurements(mask,(0,0,640,480),f.shape)
        self.assertFalse(result['valid'])
        self.assertIsNone(result['pupil_norm'])
        self.assertEqual(result['blink_state'],'uncalibrated')

if __name__=='__main__': unittest.main()
