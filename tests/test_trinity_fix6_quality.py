import unittest
import cv2
import numpy as np
from pandora.trinity.eye_quality import evaluate_eye_mask


def eye():
    mask = np.zeros((160, 240), np.uint8)
    cv2.ellipse(mask, (120, 80), (100, 52), 0, 0, 360, 1, -1)
    cv2.circle(mask, (120, 80), 35, 2, -1)
    cv2.circle(mask, (120, 80), 15, 3, -1)
    return mask


class EyeQualityTests(unittest.TestCase):
    def test_nested_candidate_and_empty_frame(self):
        result = evaluate_eye_mask(eye())
        self.assertTrue(result['valid'])
        self.assertGreater(result['quality_score'], 0)
        self.assertFalse(evaluate_eye_mask(np.zeros((160, 240), np.uint8))['valid'])

    def test_pupil_outside_iris_is_rejected(self):
        mask = np.zeros((160, 240), np.uint8)
        cv2.circle(mask, (70, 80), 15, 3, -1)
        cv2.circle(mask, (170, 80), 35, 2, -1)
        result = evaluate_eye_mask(mask)
        self.assertFalse(result['valid'])
        self.assertIsNone(result['pupil_center_roi'])

    def test_two_separate_pupils_are_rejected(self):
        mask = eye()
        cv2.circle(mask, (45, 80), 15, 3, -1)
        result = evaluate_eye_mask(mask)
        self.assertFalse(result['valid'])
        self.assertIn('fragmented_pupil', result['quality_flags'])

    def test_large_pupil_and_clipped_detection_are_rejected(self):
        mask = np.full((160, 240), 2, np.uint8)
        mask[2:158, 2:238] = 3
        self.assertFalse(evaluate_eye_mask(mask)['valid'])
        mask = eye()
        mask = mask[:, 120:]
        self.assertIn('pupil_clipped', evaluate_eye_mask(mask)['quality_flags'])
