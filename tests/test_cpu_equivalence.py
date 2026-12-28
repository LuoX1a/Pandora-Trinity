"""Semantic equivalence of the optimized Fix 14 hot paths."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from pandora.trinity.eye_quality import evaluate_eye_mask
from pandora.trinity.ritnet_inference import prepare_eye, decode_eye_mask, suppress_mask_speckles


class CpuEquivalenceTests(unittest.TestCase):
    def test_hidden_mouth_still_submits_frame_and_updates_expressions(self):
        from pandora_legacy_v4_1_1 import MouthPanel
        panel = Mock()
        panel.isVisible.return_value = False
        panel.image_label.roi_editable = False
        panel.active_mouth_backend_name = "babble"
        panel.face_paused = False
        panel.frame_counter = panel.inference_counter = 0
        panel.fps_window_start = panel.inference_fps_window_start = 0.
        panel._last_ui_refresh_at = 0.
        panel.ui_target_fps = 12.
        panel.ip = ""
        panel.worker.decoded_fps = 25.
        frame = np.full((480,640,3),91,np.uint8)
        panel.orient_camera_frame.return_value = frame
        MouthPanel.receive_frame(panel, frame)
        submission = panel.inference_worker.submit.call_args.args
        self.assertIs(submission[2],frame)
        self.assertEqual(submission[3],(0,0,640,480))
        panel.image_label.setPixmap.assert_not_called()
        panel.mouth_pipeline.process.assert_not_called()
        panel.current_unified_expressions = {"JawOpen":0.}
        result = SimpleNamespace(raw={"unified_expressions":{"JawOpen":.7}})
        MouthPanel.receive_tracker_result(panel,"babble",result)
        self.assertEqual(panel.current_unified_expressions,{"JawOpen":.7})
        panel.refresh_outputs.assert_not_called()

    def test_native_fp16_matches_lab_cast_at_all_rotations(self):
        frame = np.random.default_rng(51).integers(0, 256, (480, 640, 3), dtype=np.uint8)
        for turn in range(4):
            image = np.rot90(frame, turn)
            fp32, geometry = prepare_eye(image)
            data, mapping = prepare_eye(image, output_dtype=np.float16)
            self.assertEqual(geometry, mapping)
            self.assertTrue(data.flags.c_contiguous)
            np.testing.assert_array_equal(data.view(np.uint16), fp32.astype(np.float16).view(np.uint16))

    def test_first_maximum_and_nonfinite_logits(self):
        scores = np.random.default_rng(29).integers(-2, 3, (1, 4, 640, 400))
        for dtype in (np.float16, np.float32):
            data = scores.astype(dtype)
            data[:, :, 250:270, 20:40] = 0
            for special in (np.inf, np.nan):
                data[0, 1:3, 204, 113] = special
                before = data.copy()
                expected = data.astype(np.float32).argmax(axis=1)[0,170:470].astype(np.uint8)
                expected = cv2.resize(expected, (640,480), interpolation=cv2.INTER_NEAREST)
                actual = decode_eye_mask(data,(0,0,640,480,0,170,400,300))
                np.testing.assert_array_equal(actual, expected)
                np.testing.assert_array_equal(data, before)

    def test_connected_components_keep_original_area_threshold(self):
        for islands in (0, 5, 100):
            mask = np.zeros((480,640),np.uint8)
            mask[230:250,305:330] = 2
            mask[250:254,330:335] = 2  # Diagonally attached.
            mask[101:105,123:128] = 1  # 20 pixels is below the full-frame cutoff.
            mask[0:3,617:625] = 3
            mask[5,3:3+3*islands:3] = 1
            source = mask.copy()
            expected = mask.copy()
            for label in (1,2,3):
                _, ids, stats, _ = cv2.connectedComponentsWithStats((mask==label).astype(np.uint8), connectivity=8)
                tiny = stats[:, cv2.CC_STAT_AREA] < round(mask.size*.00007)
                tiny[0] = False
                expected[tiny[ids]] = 0
            np.testing.assert_array_equal(suppress_mask_speckles(mask),expected)
            np.testing.assert_array_equal(mask,source)

    def test_empty_and_offcenter_geometry_preserve_camera_coordinates(self):
        mask = np.ones((480,640),np.uint8)
        self.assertEqual(evaluate_eye_mask(mask)["pupil_component_count"],0)
        cv2.circle(mask,(491,393),35,2,-1)
        cv2.circle(mask,(491,393),16,3,-1)
        row = evaluate_eye_mask(mask)
        self.assertTrue(row["valid"])
        self.assertEqual(row["pupil_center_roi"],(491.,393.))
        self.assertEqual(row["iris_ring_coverage"],1.)
        mask[393,600:628] = 3
        self.assertEqual(evaluate_eye_mask(mask)["pupil_component_count"],2)

    def test_border_and_halo_do_not_depict_missing_iris_support(self):
        frame = np.zeros((240,320),np.uint8)
        cv2.circle(frame,(141,113),18,3,-1)
        row = evaluate_eye_mask(frame)
        self.assertIn("pupil_not_surrounded_by_iris",row["quality_flags"])
        self.assertNotIn("pupil_clipped",row["quality_flags"])
        self.assertIn("pupil_clipped",evaluate_eye_mask(frame[:,141:])["quality_flags"])

