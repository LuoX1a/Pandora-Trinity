"""Classic must never train gaze or OSC on a remembered point."""
import unittest
import cv2
import numpy as np
from pandora.trinity.classic_roi import ClassicHistory, detect, reading, settings

BOX = settings((40, 40, 430, 310), 20)


def packet(n, x=175, config=BOX, gen=1, stamp=None):
    image = np.full((480, 640), 160, np.uint8)
    if x is not None:
        cv2.circle(image, (x, 143), 18, 9, -1)
    return detect(image, config, n, gen, n / 30 if stamp is None else stamp)


def locked():
    h = ClassicHistory()
    for n in range(1, 5):
        assert h.update(packet(n))["valid"]
    return h


class HistoryTests(unittest.TestCase):
    def test_margin_rejects_entire_blob_even_if_center_inside(self):
        for x in (58, 68, 442, 452):
            self.assertFalse(packet(1, x)["valid"])
        self.assertTrue(packet(1, 69)["valid"])

    def test_lash_and_competing_spots(self):
        a = np.full((480, 640), 160, np.uint8)
        cv2.rectangle(a, (130, 100), (230, 105), 9, -1)
        self.assertFalse(detect(a, BOX, 1, 1, 1.)["valid"])
        for x in (209, 301):
            cv2.circle(a, (x, 190), 18, 9, -1)
        self.assertEqual(detect(a, BOX, 2, 1, 2.)["reason"], "classic_ambiguous")

    def test_hold_time_and_count_are_bounded(self):
        h = locked()
        for n in range(5, 9):
            c = h.update(packet(n, None))
            self.assertEqual(c["held"]["frame_id"], 4)
            self.assertEqual(c["held"]["center"], (175., 143.))
            self.assertFalse(c["valid"])
            self.assertIsNone(c["center"])
            self.assertEqual(c["q"], 0.)
            r = reading(c, dict(id=n, generation=1, t=c["t"]), BOX, c["size"])
            self.assertFalse(r["valid"])
            self.assertIsNone(r["features"])
        self.assertNotIn("held", h.update(packet(9, None)))
        self.assertNotIn("held", locked().update(packet(5, None, stamp=1.)))

    def test_a_jump_requires_second_independent_reading(self):
        h = locked()
        bad = h.update(packet(5, 348))
        self.assertEqual(bad["reason"], "classic_jump")
        self.assertIsNone(bad["center"])
        self.assertEqual(h.update(packet(5, 348))["reason"], "classic_out_of_order")
        self.assertFalse(h.update(packet(6, 260))["valid"])
        c = h.update(packet(7, 262))
        self.assertTrue(c["valid"])
        self.assertEqual(c["center"], (262., 143.))
        self.assertNotIn("held", c)

    def test_false_jump_does_not_displace_original(self):
        h = locked()
        h.update(packet(5, 348))
        self.assertEqual(h.update(packet(6, None))["held"]["center"], (175., 143.))
        self.assertEqual(h.update(packet(7, 172))["center"], (172., 143.))

    def test_changed_source_settings_or_size_clear_lock(self):
        for p in (packet(5, None, gen=2), packet(5, None, settings(BOX[0], 18)),
                  packet(5, None, settings((60, 40, 420, 310))),
                  dict(packet(5, None), size=(480, 640))):
            self.assertNotIn("held", locked().update(p))

    def test_independent_eyes_and_untrusted_time(self):
        h = locked()
        self.assertNotIn("held", ClassicHistory().update(packet(5, None)))
        for t in (None, float("nan"), float("inf")):
            r = h.update(dict(packet(5), t=t))
            self.assertFalse(r["valid"])
            self.assertNotIn("held", r)
        self.assertNotIn("held", h.update(packet(6, None)))

    def test_missing_blob_is_not_repeated_support(self):
        h = locked()
        self.assertFalse(h.update(packet(5, 360))["valid"])
        h.update(packet(6, None))
        self.assertFalse(h.update(packet(7, 359))["valid"])
        self.assertTrue(h.update(packet(8, 360))["valid"])

