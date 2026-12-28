import unittest
import numpy as np


class MailboxTests(unittest.TestCase):
    def test_transport_reaches_inference_while_gui_is_not_consuming(self):
        from pandora_legacy_v4_1_1 import MouthMJPEGWorker
        reader = MouthMJPEGWorker()
        notifications = []
        jobs = []
        reader.frame_available.connect(lambda: notifications.append(1))
        reader.frame_sink = lambda frame, observed, frame_id: jobs.append((frame, observed, frame_id))
        first = np.zeros((20, 30, 3), np.uint8)
        last = np.ones((20, 30, 3), np.uint8)
        reader._publish_frame(first)
        reader._publish_frame(last)
        self.assertEqual(len(jobs), 2)
        self.assertEqual(len(notifications), 1)
        self.assertIs(jobs[-1][0], last)
        self.assertEqual(jobs[-1][2], 2)
        self.assertIs(reader.take_latest_frame(), last)
        self.assertEqual(reader.last_taken_frame_id, 2)
        self.assertEqual(reader.last_taken_observed_at, jobs[-1][1])
        self.assertEqual(reader.replaced_frames, 1)

    def test_inference_results_replace_instead_of_queuing_gui_events(self):
        from pandora.trinity.ritnet_qt_worker import RITNetEyeWorker
        worker = RITNetEyeWorker()
        notifications = []
        worker.result_ready.connect(lambda value: notifications.append(value))
        worker._publish_result({'frame_id': 1})
        worker._publish_result({'frame_id': 2})
        self.assertEqual(notifications, [None])
        self.assertEqual(worker.take_latest_result()['frame_id'], 2)
        worker._publish_result({'frame_id': 3})
        self.assertEqual(len(notifications), 2)
        worker.take_latest_result()
