import unittest
from unittest.mock import Mock

import cv2
import numpy as np

from pandora.trinity.eye_temporal import EyeTemporalState
from pandora.trinity.ritnet_inference import mask_measurements


def result(point=(32, 24), valid=True, candidate=None):
    return {'valid': valid, 'pupil_frame': point if valid else None,
            'pupil_norm': (0.5, 0.5) if valid else None, 'quality_score': 0.8 if valid else 0.0,
            'pupil_candidate_frame': candidate}


class EyeTemporalTests(unittest.TestCase):
    def test_one_valid_geometry_frame_cannot_acquire(self):
        tracker = EyeTemporalState()
        first = result()
        tracker.update(first, 1, 1.0)
        self.assertEqual(first['tracking_state'], 'uncertain')
        self.assertFalse(first['valid'])
        self.assertIsNone(first['pupil_frame'])
        measurement = result((51, 25))
        tracker.update(measurement, 2, 1.04)
        self.assertEqual(measurement['tracking_state'], 'valid')
        self.assertEqual(measurement['pupil_frame'], (51, 25))

    def test_split_evidence_is_separate_from_a_decaying_hold(self):
        tracker = EyeTemporalState()
        tracker.update(result(), 1, 1.0)
        tracker.update(result(), 2, 1.04)
        early = result(valid=False, candidate=(79, 30))
        later = result(valid=False)
        tracker.update(early, 3, 1.08)
        tracker.update(later, 4, 1.12)
        self.assertEqual(early['held_observation']['frame_id'], 2)
        self.assertEqual(early['held_observation']['observed_monotonic'], 1.04)
        self.assertEqual(early['pupil_candidate_frame'], (79, 30))
        self.assertIsNone(early['pupil_frame'])
        self.assertEqual(early['tracking_state'], 'uncertain')
        self.assertGreater(early['tracking_confidence'], later['tracking_confidence'])
        expired = result(valid=False)
        tracker.update(expired, 5, 1.17)
        self.assertEqual(expired['tracking_state'], 'lost')
        self.assertIsNone(expired['held_observation'])

    def test_old_frames_and_source_reset_cannot_reuse_position(self):
        tracker = EyeTemporalState()
        tracker.update(result(), 10, 3.0)
        tracker.update(result(), 11, 3.04)
        self.assertFalse(tracker.update(result(), 10, 3.08))
        tracker.reset()
        missing = result(valid=False)
        tracker.update(missing, 12, 3.08)
        self.assertIsNone(missing['held_observation'])
        self.assertEqual(missing['tracking_state'], 'lost')

    def test_disconnected_iris_retains_candidate_but_not_measurement(self):
        mask = np.zeros((100, 160), np.uint8)
        cv2.circle(mask, (45, 50), 22, 2, -1)
        cv2.circle(mask, (45, 50), 12, 3, -1)
        cv2.circle(mask, (112, 50), 16, 2, -1)
        evidence = mask_measurements(mask, (0, 0, 160, 100), mask.shape)
        self.assertIn('fragmented_iris', evidence['quality_flags'])
        self.assertEqual(evidence['pupil_candidate_frame'], (45, 50))
        self.assertIsNone(evidence['pupil_frame'])
        self.assertFalse(evidence['valid'])


class SourceChangeTests(unittest.TestCase):
    def test_old_source_cannot_publish_after_switch(self):
        from pandora_legacy_v4_1_1 import MouthMJPEGWorker
        reader = MouthMJPEGWorker()
        reader.frame_sink = Mock()
        reader.set_source('sourceA', 'urlA')
        old_source = reader._source
        reader.set_source('sourceB', 'urlB')
        frame = np.zeros((8, 8, 3), dtype=np.uint8)
        reader._publish_frame(frame, old_source)
        self.assertIsNone(reader.take_latest_frame())
        reader.frame_sink.assert_not_called()
        reader._publish_frame(frame, reader._source)
        self.assertIs(reader.take_latest_frame(), frame)
        reader.frame_sink.assert_called_once()
