import unittest
from unittest.mock import Mock

import cv2
import numpy as np

from pandora.trinity.mjpeg import newest_jpeg
from pandora.trinity.ritnet_inference import INPUT_CONTRACT, decode_eye_mask,prepare_eye
from pandora.trinity.vr_calibration import verified_eye


class InputIntegrityTests(unittest.TestCase):
    def test_fragmented_markers_partial_and_latest_complete_payload(self):
        buf=bytearray(b"boundary\xff")
        self.assertEqual(newest_jpeg(buf),(None,0))
        buf.extend(b"\xd8ONE\xff\xd9\xff\xd8TWO\xff\xd9\xff\xd8THR")
        self.assertEqual(newest_jpeg(buf),(b"\xff\xd8TWO\xff\xd9",2))
        self.assertEqual(buf,b"\xff\xd8THR")
        buf.extend(b"EE\xff\xd9")
        self.assertEqual(newest_jpeg(buf),(b"\xff\xd8THREE\xff\xd9",1))

    def test_original_receipt_time_and_rotation_without_gui_consumer(self):
        from pandora_legacy_v4_1_1 import MouthMJPEGWorker
        reader=MouthMJPEGWorker()
        reader.set_eye_rotation(90)
        sink=Mock()
        reader.frame_sink=sink
        frame=np.arange(60*80*3,dtype=np.uint8).reshape(60,80,3)
        reader._publish_frame(frame,observed_at=123.4)
        received,clock,_=sink.call_args.args
        np.testing.assert_array_equal(received,np.rot90(frame,-1))
        self.assertEqual(clock,123.4)
        self.assertIs(received,reader.take_latest_frame())

    def test_padding_is_excluded_at_all_four_angles(self):
        original=np.zeros((480,640,3),np.uint8)
        for turns in range(4):
            frame=np.rot90(original,turns)
            tensor,mapping=prepare_eye(frame)
            x,y,w,h,ox,oy,nw,nh=mapping
            self.assertEqual(tensor.shape,(1,1,640,400))
            labels=np.full((640,400),3,np.uint8)
            labels[oy:oy+nh,ox:ox+nw]=0
            labels[oy,ox]=1
            labels[oy+nh-1,ox+nw-1]=2
            restored=decode_eye_mask(labels,mapping)
            self.assertEqual(restored.shape,frame.shape[:2])
            self.assertFalse(np.any(restored==3))
            self.assertEqual(restored[0,0],1)
            self.assertEqual(restored[-1,-1],2)

    def test_vr_rejects_old_cropped_and_pupil_only_samples(self):
        raw=np.zeros((480,640),np.uint8)
        raw[200:240,200:240]=3
        s=dict(segmentation_raw=raw,frame_size_px=(640,480),input_contract=INPUT_CONTRACT,
               input_mapping=(0,0,640,480,0,170,400,300),ocular_geometry=dict(clipped=False,
               fractions=[0.,0.,1.],opening=.05,gaze_features=None),tracking_state="lost")
        self.assertIsNone(verified_eye(s))
        alleged=dict(s,tracking_state="valid",geometry_valid=True,ocular_geometry=dict(s["ocular_geometry"],gaze_features=[.5]*12))
        self.assertIsNone(verified_eye(alleged))
        self.assertIsNone(verified_eye(dict(s,input_contract="historical")))
        self.assertIsNone(verified_eye(dict(s,input_mapping=(50,0,590,480,0,170,400,300))))

